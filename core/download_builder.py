from __future__ import annotations

from urllib.parse import quote

from config import BASE_URL


def _normalize_file_path(file_path: str) -> str:
    """规范化文件路径为绝对路径格式
    ----------
    Args:
        file_path: 输入的文件路径
    ----------
    Returns:
        以 / 开头的规范化路径
    """
    normalized = (file_path or "").strip()
    if not normalized:
        raise ValueError("file_path 不能为空")

    if not normalized.startswith("/"):
        normalized = f"/{normalized}"
    return normalized


def build_single_file_url(share_id: str) -> str:
    """构造单文件分享下载直链
    ----------
    Args:
        share_id: 单文件分享ID
    ----------
    Returns:
        单文件下载直链
    """
    return f"{BASE_URL}/f/{share_id}/?dl=1"


def build_folder_file_url(share_id: str, file_path: str) -> str:
    """构造文件夹内文件下载直链
    ----------
    Args:
        share_id: 文件夹分享ID
        file_path: 文件在分享中的相对路径
    ----------
    Returns:
        文件下载直链
    """
    normalized_path = _normalize_file_path(file_path)
    encoded_path = quote(normalized_path, safe="/")
    return f"{BASE_URL}/d/{share_id}/files/?p={encoded_path}&dl=1"
