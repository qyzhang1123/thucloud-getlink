from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import List, Optional

from core import (
    InvalidShareUrlError,
    PasswordRequiredError,
    TraversalError,
    build_folder_file_url,
    build_single_file_url,
    parse_share_url,
    traverse_directory,
)
from core.api_client import APIRequestError


@dataclass
class LinkRecord:
    index: int
    path: str
    url: str


@dataclass
class ExtractResult:
    share_id: str
    share_type: str
    total_files: int
    records: List[LinkRecord]


def normalize_display_path(path: str) -> str:
    return path.lstrip("/") if path.startswith("/") else path


def normalize_folder_input(folder: Optional[str]) -> str:
    raw = (folder or "").strip().replace("\\", "/")
    if not raw or raw == "/":
        return "/"

    if not raw.startswith("/"):
        raw = f"/{raw}"

    normalized = raw.rstrip("/")
    return normalized or "/"


def to_relative_display_path(file_path: str, start_folder: str) -> str:
    normalized_file = file_path.strip() or "/"
    normalized_start = normalize_folder_input(start_folder)

    if normalized_start == "/":
        return normalize_display_path(normalized_file)

    prefix = f"{normalized_start}/"
    if normalized_file.startswith(prefix):
        return normalized_file[len(prefix):]

    return normalize_display_path(normalized_file)


def escape_quoted_field(value: str) -> str:
    return value.replace("\\", "\\\\").replace('"', '\\"')


def build_record_line(path: str, url: str, index: Optional[int] = None) -> str:
    safe_path = escape_quoted_field(path)
    safe_url = escape_quoted_field(url)
    if index is None:
        return f'"{safe_path}" "{safe_url}"'
    return f'{index} "{safe_path}" "{safe_url}"'


def build_report_header(share_id: str, share_type: str, total_files: int) -> List[str]:
    type_label = "folder" if share_type == "d" else "single-file"
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    return [
        "# 清华云盘直链提取结果",
        f"# share_id: {share_id}",
        f"# type: {type_label}",
        f"# total_files: {total_files}",
        f"# generated_at: {timestamp}",
        "",
    ]


def extract_links(
    url: str,
    folder: Optional[str] = None,
    password: Optional[str] = None,
    debug: bool = False,
) -> ExtractResult:
    share_id, share_type = parse_share_url(url)

    if share_type == "f":
        return ExtractResult(
            share_id=share_id,
            share_type=share_type,
            total_files=1,
            records=[LinkRecord(index=1, path="file", url=build_single_file_url(share_id))],
        )

    start_folder = normalize_folder_input(folder)
    file_paths = traverse_directory(
        share_id,
        debug=debug,
        password=(password or None),
        start_path=start_folder,
    )

    records: List[LinkRecord] = []
    for idx, path in enumerate(file_paths, start=1):
        records.append(
            LinkRecord(
                index=idx,
                path=to_relative_display_path(path, start_folder),
                url=build_folder_file_url(share_id, path),
            )
        )

    return ExtractResult(
        share_id=share_id,
        share_type=share_type,
        total_files=len(records),
        records=records,
    )


def result_to_lines(result: ExtractResult) -> List[str]:
    lines = build_report_header(
        share_id=result.share_id,
        share_type=result.share_type,
        total_files=result.total_files,
    )

    for record in result.records:
        index = record.index if result.share_type == "d" else None
        lines.append(build_record_line(record.path, record.url, index=index))

    return lines


def write_result_file(output_file: str, result: ExtractResult) -> None:
    content = "\n".join(result_to_lines(result)) + "\n"
    with open(output_file, "w", encoding="utf-8") as f:
        f.write(content)


__all__ = [
    "APIRequestError",
    "ExtractResult",
    "InvalidShareUrlError",
    "LinkRecord",
    "PasswordRequiredError",
    "TraversalError",
    "extract_links",
    "write_result_file",
]
