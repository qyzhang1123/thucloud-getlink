#!/usr/bin/env python3
from __future__ import annotations

"""
清华云盘直链提取工具 - 主程序入口
从分享链接中提取文件直链（支持文件夹和单文件）
"""

import sys
import argparse
import getpass
from datetime import datetime
from typing import List, Optional

# 导入核心模块
from core import (
    parse_share_url,
    InvalidShareUrlError,
    traverse_directory,
    TraversalError,
    build_folder_file_url,
    build_single_file_url,
)
from core.api_client import APIRequestError, PasswordRequiredError


def print_usage() -> None:
    """打印命令行使用说明
    ----------
    Returns:
        None
    """
    print("使用方法：")
    print(f"  {sys.argv[0]} <清华云盘分享链接>")
    print("示例：")
    print(f"  {sys.argv[0]} https://cloud.tsinghua.edu.cn/d/abc123/")
    print(f"  {sys.argv[0]} https://cloud.tsinghua.edu.cn/f/def456/")
    print(f"  {sys.argv[0]} https://cloud.tsinghua.edu.cn/d/abc123/ -f folder1")
    print(f"  {sys.argv[0]} https://cloud.tsinghua.edu.cn/d/abc123/ -o links.txt")


def normalize_display_path(path: str) -> str:
    """规范化展示路径
    ----------
    Args:
        path: 原始路径
    ----------
    Returns:
        用于输出展示的相对路径
    """
    return path.lstrip("/") if path.startswith("/") else path


def normalize_folder_input(folder: Optional[str]) -> str:
    """规范化用户输入的起始目录
    ----------
    Args:
        folder: 用户输入目录，可为 None 或空字符串
    ----------
    Returns:
        规范化后的绝对目录路径，默认 "/"
    """
    raw = (folder or "").strip().replace("\\", "/")
    if not raw or raw == "/":
        return "/"

    if not raw.startswith("/"):
        raw = f"/{raw}"

    normalized = raw.rstrip("/")
    return normalized or "/"


def to_relative_display_path(file_path: str, start_folder: str) -> str:
    """将绝对文件路径转为展示用相对路径
    ----------
    Args:
        file_path: 文件绝对路径
        start_folder: 起始目录（已规范化）
    ----------
    Returns:
        展示用相对路径
    """
    normalized_file = file_path.strip() or "/"
    normalized_start = normalize_folder_input(start_folder)

    if normalized_start == "/":
        return normalize_display_path(normalized_file)

    prefix = f"{normalized_start}/"
    if normalized_file.startswith(prefix):
        return normalized_file[len(prefix):]

    # 非预期前缀时回退到根目录相对展示，避免输出空路径
    return normalize_display_path(normalized_file)


def output_lines(
    terminal_lines: List[str],
    output_file: Optional[str] = None,
    file_lines: Optional[List[str]] = None,
) -> None:
    """输出结果到控制台，并可选导出到文件
    ----------
    Args:
        terminal_lines: 终端输出文本行列表
        output_file: 导出文件路径，None 表示不导出
        file_lines: 文件导出文本行列表，未提供时复用终端输出
    ----------
    Returns:
        None
    """
    terminal_content = "\n".join(terminal_lines)
    print(terminal_content)

    if output_file:
        export_lines = file_lines if file_lines is not None else terminal_lines
        file_content = "\n".join(export_lines)
        with open(output_file, "w", encoding="utf-8") as f:
            f.write(file_content + "\n")
        print(f"\n结果已导出到文件: {output_file}")


def escape_quoted_field(value: str) -> str:
    """将字段转为可安全放入双引号的文本
    ----------
    Args:
        value: 原始字段值
    ----------
    Returns:
        转义后的字段值
    """
    return value.replace("\\", "\\\\").replace('"', '\\"')


def build_report_header(share_id: str, share_type: str, total_files: int) -> List[str]:
    """构建结果头部注释行
    ----------
    Args:
        share_id: 分享ID
        share_type: 分享类型 (d/f)
        total_files: 文件总数
    ----------
    Returns:
        头部注释行列表
    """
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


def build_record_line(path: str, url: str, index: Optional[int] = None) -> str:
    """构建单条结果记录行
    ----------
    Args:
        path: 文件路径
        url: 下载直链
        index: 文件编号，None 表示不输出编号
    ----------
    Returns:
        双引号包裹并以空格分隔的记录行
    """
    safe_path = escape_quoted_field(path)
    safe_url = escape_quoted_field(url)
    if index is None:
        return f'"{safe_path}" "{safe_url}"'
    return f'{index} "{safe_path}" "{safe_url}"'


def parse_args() -> argparse.Namespace:
    """解析命令行参数
    ----------
    Returns:
        参数命名空间
    """
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("url", nargs="?", help="清华云盘分享链接")
    parser.add_argument(
        "-f",
        "--folder",
        help="仅提取指定子目录（如 folder1、/folder1，默认 / 表示整个目录）",
    )
    parser.add_argument("-o", "--output", help="导出结果到指定文件")
    parser.add_argument("--debug", action="store_true", help="输出调试信息")
    parser.add_argument("-h", "--help", action="store_true", help="显示帮助信息")
    return parser.parse_args()


def process_folder(
    share_id: str,
    debug: bool = False,
    folder: str = "/",
) -> tuple[int, List[str], List[str]]:
    """处理文件夹分享并输出所有文件下载链接
    ----------
    Args:
        share_id: 文件夹分享ID
        debug: 是否输出调试信息
    ----------
    Returns:
        (进程退出码, 终端输出行, 文件输出行)
    """
    start_folder = normalize_folder_input(folder)
    print("正在获取文件列表，请稍候...")
    password: Optional[str] = None
    password_attempts = 0
    max_password_attempts = 3

    while True:
        try:
            file_paths = traverse_directory(
                share_id,
                debug=debug,
                password=password,
                start_path=start_folder,
            )
            break
        except PasswordRequiredError:
            password_attempts += 1
            if password_attempts > max_password_attempts:
                print("密码尝试次数过多，程序退出。")
                return 1, [], []

            if password is not None:
                print("密码错误，请重新输入。")

            password = ask_password_interactively()
            if not password:
                print("未输入密码，程序退出。")
                return 1, [], []
        except (APIRequestError, TraversalError) as e:
            print(f"获取文件列表失败：{e}")
            return 1, [], []

    if not file_paths:
        if start_folder == "/":
            print("未找到任何文件，请检查分享是否有效或需要密码。")
        else:
            print(f"指定目录 {start_folder} 下未找到任何文件。")
        return 0, [], []

    terminal_lines = [f"共找到 {len(file_paths)} 个文件，下载链接如下："]
    file_lines = build_report_header(share_id=share_id, share_type="d", total_files=len(file_paths))
    for index, path in enumerate(file_paths, start=1):
        url = build_folder_file_url(share_id, path)
        display_path = to_relative_display_path(path, start_folder)
        formatted_line = build_record_line(display_path, url, index=index)
        terminal_lines.append(formatted_line)
        file_lines.append(formatted_line)
    return 0, terminal_lines, file_lines


def process_single_file(share_id: str) -> tuple[List[str], List[str]]:
    """处理单文件分享并输出下载链接
    ----------
    Args:
        share_id: 单文件分享ID
    ----------
    Returns:
        (终端输出行, 文件输出行)
    """
    url = build_single_file_url(share_id)
    formatted_line = build_record_line("file", url)
    terminal_lines = ["文件下载直链如下：", formatted_line]
    file_lines = build_report_header(share_id=share_id, share_type="f", total_files=1)
    file_lines.append(formatted_line)
    return terminal_lines, file_lines


def ask_output_file_interactively() -> Optional[str]:
    """交互式询问是否导出结果文件
    ----------
    Returns:
        导出文件路径，不导出时返回 None
    """
    choice = input("是否导出结果到文件？(y/N): ").strip().lower()
    if choice not in {"y", "yes"}:
        return None

    output_file = input("请输入导出文件名（默认 links.txt）: ").strip()
    return output_file or "links.txt"


def ask_folder_interactively() -> str:
    """交互式读取可选起始目录
    ----------
    Returns:
        用户输入目录，留空表示默认根目录
    """
    return input("请输入要提取的子目录（默认为根目录）: ").strip()


def ask_password_interactively() -> Optional[str]:
    """交互式读取分享访问密码
    ----------
    Returns:
        密码字符串，留空时返回 None
    """
    password = getpass.getpass("该分享需要访问密码，请输入密码（留空取消）: ").strip()
    if not password:
        return None
    return password


def main() -> None:
    """程序主函数
    ----------
    Returns:
        None
    """
    args = parse_args()
    if args.help:
        print_usage()
        sys.exit(0)

    output_file = args.output
    debug = args.debug
    interactive_mode = not args.url

    # 获取命令行参数或进入交互模式
    if interactive_mode:
        print_usage()
        url = input("请输入清华云盘分享链接：").strip()
        if not url:
            print("未输入链接，程序退出。")
            sys.exit(1)
        if not output_file:
            output_file = ask_output_file_interactively()
    else:
        url = args.url.strip()

    # 解析链接
    try:
        share_id, share_type = parse_share_url(url)
    except InvalidShareUrlError as e:
        print(f"链接解析失败：{e}")
        sys.exit(1)

    print(f"分享ID: {share_id}, 类型: {'文件夹' if share_type == 'd' else '文件'}")

    # 根据类型处理
    if share_type == 'd':
        folder_input = args.folder
        if interactive_mode and args.folder is None:
            folder_input = ask_folder_interactively()

        normalized_folder = normalize_folder_input(folder_input)
        exit_code, terminal_lines, file_lines = process_folder(
            share_id,
            debug=debug,
            folder=normalized_folder,
        )
        if exit_code != 0:
            sys.exit(exit_code)
        if terminal_lines:
            output_lines(terminal_lines, output_file, file_lines=file_lines)
    else:  # share_type == 'f'
        terminal_lines, file_lines = process_single_file(share_id)
        output_lines(terminal_lines, output_file, file_lines=file_lines)


if __name__ == "__main__":
    main()