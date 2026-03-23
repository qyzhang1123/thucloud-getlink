from __future__ import annotations

from collections import deque
from typing import List, Optional

from core.api_client import APIRequestError, PasswordRequiredError, SeafileAPIClient


class TraversalError(RuntimeError):
    """目录递归遍历失败异常"""


def _join_dir(base: str, name: str) -> str:
    """拼接目录路径
    ----------
    Args:
        base: 基础目录
        name: 子目录或文件名
    ----------
    Returns:
        拼接后的路径
    """
    if base == "/":
        return f"/{name}"
    return f"{base.rstrip('/')}/{name}"


def _normalize_path(path: str) -> str:
    """规范化路径字符串
    ----------
    Args:
        path: 原始路径
    ----------
    Returns:
        规范化后的绝对路径
    """
    cleaned = (path or "").strip()
    if not cleaned:
        return "/"
    if not cleaned.startswith("/"):
        cleaned = f"/{cleaned}"
    cleaned = cleaned.rstrip("/")
    return cleaned or "/"


def _extract_name(item: dict) -> str:
    """从目录项中提取文件名或目录名
    ----------
    Args:
        item: 原始目录项字典
    ----------
    Returns:
        条目名称，无法识别时返回空字符串
    """
    for key in ("name", "obj_name", "file_name", "folder_name"):
        value = item.get(key)
        if isinstance(value, str) and value:
            return value

    # 兼容仅返回完整路径字段的情况
    for key in ("folder_path", "file_path", "path"):
        value = item.get(key)
        if isinstance(value, str) and value:
            normalized = value.rstrip("/")
            if not normalized:
                return ""
            return normalized.split("/")[-1]
    return ""


def _extract_full_path(item: dict) -> str:
    """从目录项中提取完整路径
    ----------
    Args:
        item: 原始目录项字典
    ----------
    Returns:
        完整路径，缺失时返回空字符串
    """
    for key in ("file_path", "folder_path", "path"):
        value = item.get(key)
        if isinstance(value, str) and value:
            return _normalize_path(value)
    return ""


def _extract_type(item: dict) -> str:
    """从目录项中提取标准化类型
    ----------
    Args:
        item: 原始目录项字典
    ----------
    Returns:
        "dir" 或 "file"，无法识别时返回空字符串
    """
    raw_type = item.get("type")
    if isinstance(raw_type, str):
        lowered = raw_type.lower()
        if lowered in {"dir", "directory", "folder"}:
            return "dir"
        if lowered in {"file", "regular"}:
            return "file"

    is_dir_value = item.get("is_dir")
    is_file_value = item.get("is_file")

    def _as_bool(value: object) -> bool:
        if isinstance(value, bool):
            return value
        if isinstance(value, int):
            return value != 0
        if isinstance(value, str):
            return value.strip().lower() in {"1", "true", "yes", "y"}
        return False

    if _as_bool(is_dir_value):
        return "dir"
    if _as_bool(is_file_value):
        return "file"

    # 仅返回字段名时可推断类型
    if "folder_name" in item or "folder_path" in item:
        return "dir"
    if "file_name" in item or "file_path" in item:
        return "file"

    # 某些响应只提供 is_dir 且值为 false，此时可视为文件
    if "is_dir" in item and not _as_bool(is_dir_value):
        return "file"

    return ""


def traverse_directory(
    share_id: str,
    debug: bool = False,
    password: Optional[str] = None,
    start_path: str = "/",
) -> List[str]:
    """递归遍历公开分享目录并返回所有文件路径
    ----------
    Args:
        share_id: 目录分享ID
        debug: 是否输出调试信息
        password: 分享访问密码，未提供表示无密码
        start_path: 递归起始目录，默认从根目录开始
    ----------
    Returns:
        文件绝对路径列表
    """
    normalized_start_path = _normalize_path(start_path)
    client = SeafileAPIClient(password=password)
    queue = deque([normalized_start_path])
    visited_dirs = {normalized_start_path}
    seen_files = set()
    file_paths: List[str] = []

    while queue:
        current_dir = queue.popleft()
        try:
            dirents = client.get_dirents(share_id, current_dir)
        except PasswordRequiredError:
            raise
        except APIRequestError as exc:
            raise TraversalError(f"读取目录失败 {current_dir}: {exc}") from exc

        if debug:
            print(f"[DEBUG] dir={current_dir}, entries={len(dirents)}")
            if dirents:
                first = dirents[0]
                if isinstance(first, dict):
                    print(f"[DEBUG] first-entry-keys={sorted(first.keys())}")

        for item in dirents:
            if not isinstance(item, dict):
                continue

            item_type = _extract_type(item)
            name = _extract_name(item)
            full_path = _extract_full_path(item)

            if not full_path:
                if not isinstance(name, str) or not name:
                    continue
                full_path = _normalize_path(_join_dir(current_dir, name))

            if not isinstance(name, str) or not name:
                # 当仅有 path 字段时，由 full_path 补回展示名
                name = full_path.split("/")[-1]

            if not name:
                continue

            if item_type == "dir":
                if full_path not in visited_dirs:
                    visited_dirs.add(full_path)
                    queue.append(full_path)
                elif debug:
                    print(f"[DEBUG] skip visited dir: {full_path}")
            elif item_type == "file":
                if full_path not in seen_files:
                    seen_files.add(full_path)
                    file_paths.append(full_path)
            elif debug:
                print(f"[DEBUG] skip entry: name={name}, raw={item}")

    return file_paths
