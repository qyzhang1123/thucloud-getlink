from __future__ import annotations

from typing import Any, Dict, List, Optional
from urllib.parse import unquote

import requests

from config import BASE_URL, REQUEST_TIMEOUT, RETRY_COUNT, USER_AGENT, VERIFY_SSL


class APIRequestError(RuntimeError):
    """API 请求失败异常"""


class PasswordRequiredError(APIRequestError):
    """分享链接需要访问密码"""


class SeafileAPIClient:
    """
    Seafile API 客户端，最小化封装，仅支持公开目录分享的目录项读取
    """

    def __init__(
        self,
        base_url: str = BASE_URL,
        timeout: int = REQUEST_TIMEOUT,
        retry_count: int = RETRY_COUNT,
        password: Optional[str] = None,
    ) -> None:
        """初始化 API 客户端
        ----------
        Args:
            base_url: API 基础地址
            timeout: 单次请求超时时间（秒）
            retry_count: 请求失败时的重试次数
            password: 分享访问密码，未提供表示无密码
        ----------
        Returns:
            None
        """
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.retry_count = max(0, retry_count)
        self.password = password
        self.password_verified = False
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": USER_AGENT})

    def get_dirents(
        self,
        share_id: str,
        path: str = "/",
        _allow_password_retry: bool = True,
    ) -> List[Dict[str, Any]]:
        """读取分享目录下的目录项列表
        ----------
        Args:
            share_id: 分享ID
            path: 目录路径，默认根目录
        ----------
        Returns:
            目录项列表
        """
        normalized_path = path if path.startswith("/") else f"/{path}"
        path_no_leading_slash = normalized_path.lstrip("/")

        if self.password and _allow_password_retry and not self.password_verified:
            if self._try_password_verification(share_id):
                self.password_verified = True
            else:
                raise PasswordRequiredError("访问密码错误或验证失败")

        # 清华云盘（Seafile）在不同版本可能使用不同参数名
        path_with_trailing_slash = (
            f"{normalized_path}/" if normalized_path != "/" else normalized_path
        )
        path_variants = [
            normalized_path,
            path_with_trailing_slash,
            path_no_leading_slash,
            path_no_leading_slash.rstrip("/"),
        ]

        request_candidates = []
        for param_name in ("p", "path", "dir"):
            for variant in path_variants:
                request_candidates.append(
                    (
                        f"{self.base_url}/api/v2.1/share-links/{share_id}/dirents/",
                        {param_name: variant},
                    )
                )

        last_error: Optional[Exception] = None
        for endpoint, params in request_candidates:
            for _ in range(self.retry_count + 1):
                try:
                    response = self.session.get(
                        endpoint,
                        params=params,
                        timeout=self.timeout,
                        verify=VERIFY_SSL,
                    )
                except requests.RequestException as exc:
                    last_error = exc
                    continue

                if response.status_code == 404:
                    last_error = APIRequestError("分享不存在、已失效，或目录接口不可用")
                    break
                if response.status_code in {401, 403}:
                    if self.password and _allow_password_retry and not self.password_verified:
                        if self._try_password_verification(share_id):
                            self.password_verified = True
                            return self.get_dirents(
                                share_id=share_id,
                                path=path,
                                _allow_password_retry=False,
                            )

                    if self.password:
                        raise PasswordRequiredError("访问密码错误或验证失败")
                    raise PasswordRequiredError("该分享需要访问密码")
                if response.status_code >= 500:
                    last_error = APIRequestError(f"服务端错误：HTTP {response.status_code}")
                    continue
                if response.status_code != 200:
                    last_error = APIRequestError(
                        f"请求失败：HTTP {response.status_code} - {response.text[:120]}"
                    )
                    break

                try:
                    payload = response.json()
                except ValueError as exc:
                    last_error = APIRequestError("返回内容不是合法 JSON")
                    if _ == self.retry_count:
                        raise APIRequestError("返回内容不是合法 JSON") from exc
                    continue

                dirents = self._extract_dirents(payload)
                if dirents is not None:
                    if normalized_path != "/" and not self._looks_like_requested_dir(dirents, normalized_path):
                        last_error = APIRequestError("接口返回目录与请求路径不匹配")
                        break
                    return dirents

                last_error = APIRequestError("响应缺少可识别的目录项字段")
                break

        raise APIRequestError(f"请求目录列表失败：{last_error}")

    @staticmethod
    def _extract_dirents(payload: Any) -> Optional[List[Dict[str, Any]]]:
        """从不同响应结构中提取目录项列表"""
        if isinstance(payload, list):
            return [item for item in payload if isinstance(item, dict)]

        if not isinstance(payload, dict):
            return None

        for key in ("dirent_list", "entries", "results", "items", "objects"):
            value = payload.get(key)
            if isinstance(value, list):
                return [item for item in value if isinstance(item, dict)]

        return None

    @staticmethod
    def _normalize_path(path: str) -> str:
        cleaned = unquote((path or "").strip())
        if not cleaned:
            return "/"
        if not cleaned.startswith("/"):
            cleaned = f"/{cleaned}"
        cleaned = cleaned.rstrip("/")
        return cleaned or "/"

    def _looks_like_requested_dir(self, dirents: List[Dict[str, Any]], requested_path: str) -> bool:
        """判断目录项是否与目标目录匹配"""
        requested = self._normalize_path(requested_path)
        requested_prefix = f"{requested}/"
        has_path_field = False

        for item in dirents:
            if not isinstance(item, dict):
                continue

            for key in ("folder_path", "file_path", "path"):
                value = item.get(key)
                if not isinstance(value, str) or not value.strip():
                    continue

                has_path_field = True
                normalized = self._normalize_path(value)
                if normalized.startswith(requested_prefix):
                    return True

        # 若响应里没有任何路径字段，则无法做路径校验，默认接受
        return not has_path_field

    def _try_password_verification(self, share_id: str) -> bool:
        """尝试使用密码验证分享链接"""
        if not self.password:
            return False

        web_share_url = f"{self.base_url}/d/{share_id}/"

        try:
            self.session.get(
                web_share_url,
                timeout=self.timeout,
                verify=VERIFY_SSL,
            )
        except requests.RequestException:
            pass

        csrf_token = self.session.cookies.get("csrftoken") or self.session.cookies.get("sfcsrftoken")
        common_headers = {"Referer": web_share_url}
        if csrf_token:
            common_headers["X-CSRFToken"] = csrf_token

        verify_targets = [
            web_share_url,
            f"{self.base_url}/api/v2.1/share-links/{share_id}/",
            f"{self.base_url}/api/v2.1/share-links/{share_id}/verify/",
            f"{self.base_url}/api2/share-links/{share_id}/",
        ]

        for endpoint in verify_targets:
            for password_key in ("password", "passwd", "pwd", "share_pwd"):
                for send_as_json in (False, True):
                    try:
                        if send_as_json:
                            response = self.session.post(
                                endpoint,
                                json={password_key: self.password},
                                headers=common_headers,
                                timeout=self.timeout,
                                verify=VERIFY_SSL,
                                allow_redirects=True,
                            )
                        else:
                            response = self.session.post(
                                endpoint,
                                data={password_key: self.password},
                                headers=common_headers,
                                timeout=self.timeout,
                                verify=VERIFY_SSL,
                                allow_redirects=True,
                            )
                    except requests.RequestException:
                        continue

                    if response.status_code in {200, 204, 301, 302, 303, 307, 308}:
                        if self._probe_dirents_access(share_id):
                            return True

        return False

    def _probe_dirents_access(self, share_id: str) -> bool:
        """探测目录接口是否已解锁"""
        endpoint = f"{self.base_url}/api/v2.1/share-links/{share_id}/dirents/"
        for params in ({"p": "/"}, {"path": "/"}, {"dir": "/"}):
            try:
                response = self.session.get(
                    endpoint,
                    params=params,
                    timeout=self.timeout,
                    verify=VERIFY_SSL,
                )
            except requests.RequestException:
                continue

            if response.status_code != 200:
                continue

            try:
                payload = response.json()
            except ValueError:
                continue

            if self._extract_dirents(payload) is not None:
                return True

        return False
