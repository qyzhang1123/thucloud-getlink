from __future__ import annotations

import re
from urllib.parse import urlparse


class InvalidShareUrlError(ValueError):
    """分享链接格式非法异常"""


def parse_share_url(url: str) -> tuple[str, str]:
    """解析清华云盘分享链接
    ----------
    Args:
        url: 分享链接字符串
    ----------
    Returns:
        (share_id, share_type) 二元组
         - share_id: 分享ID字符串
         - share_type: 分享类型字符串，d 表示目录分享，f 表示单文件分享
    """
    if not url or not url.strip():
        raise InvalidShareUrlError("链接不能为空")

    parsed = urlparse(url.strip())
    if parsed.scheme not in {"https"}:
        raise InvalidShareUrlError("链接必须以 https:// 开头")

    host = parsed.netloc.lower()
    if host != "cloud.tsinghua.edu.cn":
        raise InvalidShareUrlError("仅支持 cloud.tsinghua.edu.cn 域名")

    # 兼容结尾斜杠
    path = parsed.path.rstrip("/")
    match = re.fullmatch(r"/(d|f)/([A-Za-z0-9_-]+)", path)
    if not match:
        raise InvalidShareUrlError("仅支持 /d/<id>/ 或 /f/<id>/ 形式的分享链接")

    share_type, share_id = match.group(1), match.group(2)
    return share_id, share_type
