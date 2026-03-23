## thucloud-getlink

从清华云盘公开分享链接生成可下载直链，支持：


当前版本支持公开分享与密码分享。

## 安装

```bash
pip install -r requirements.txt
```

## 使用

	├── __init__.py
	├── share_parser.py
	├── api_client.py
	├── download_builder.py
	└── directory_traverser.py
python main.py "https://cloud.tsinghua.edu.cn/d/<share_id>/"
python main.py "https://cloud.tsinghua.edu.cn/d/<share_id>/" -f folder1
python main.py "https://cloud.tsinghua.edu.cn/d/<share_id>/" -o links.txt
```

如果不传参数，程序会进入交互式输入，并询问是否导出到文件；当链接是文件夹分享时，还会询问可选子目录。

子目录参数说明：

- `-f/--folder` 用于仅提取某个子目录下的文件（递归）
- 支持如 `folder1`、`/folder1`、`folder1/`、`/folder1/` 四种写法
 
 ## 项目结构
 
 ```text
 .
 ├── main.py                  # CLI 入口文件
 ├── ui_app.py               # GUI 应用（PySide6）
 ├── app_service.py          # 服务层（业务逻辑）
 ├── quickstart.py           # 一键启动脚本
 ├── config.py
 ├── requirements.txt
 ├── build_windows.ps1       # Windows EXE 打包脚本
 └── core/
 	├── __init__.py
 	├── share_parser.py
 	├── api_client.py
 	├── download_builder.py
 	└── directory_traverser.py
 ```
 
 ## 常见错误
 
 - 链接解析失败：链接格式不合法，或不是 `cloud.tsinghua.edu.cn` 域名
 - 获取文件列表失败：分享失效、需要密码，或网络/API 异常
 
 ## 说明
 
 - 后端依赖 `requests`
 - GUI 依赖 `PySide6`（Python 3.8+）
 - 已在 Python 3.9+ 测试可用
 - Windows 打包需要 PyInstaller 和相应的资源文件
 
 ## Windows 打包
 
 ```bash
 powershell .\build_windows.ps1
 ```
 
 打包后的 EXE 将位于 `release/` 目录中。
- 不传 `-f` 或传 `-f /` 等价，都会递归整个目录
- 指定子目录时，输出路径会相对该子目录显示（例如 `"file1"`）

若分享需要访问密码：

- 命令行直接传链接时，会在回车执行后提示输入密码
- 交互式输入链接时，同样会在需要时提示输入密码
- 密码输入错误会立即提示重试（最多 3 次）
- 密码留空表示取消本次处理

## 输出说明

- 文件分享输出示例：

```text
# 清华云盘直链提取结果
# share_id: <id>
# type: single-file
# total_files: 1
"file" "https://cloud.tsinghua.edu.cn/f/<id>/?dl=1"
```

- 文件夹分享输出示例：

# type: folder
# total_files: N
# generated_at: 2026-03-20 14:32:10

1 "folder1/file1" "https://cloud.tsinghua.edu.cn/d/<id>/files/?p=/folder1/file1&dl=1"
2 "folder1/file2" "https://cloud.tsinghua.edu.cn/d/<id>/files/?p=/folder1/file2&dl=1"
3 "file3" "https://cloud.tsinghua.edu.cn/d/<id>/files/?p=/file3&dl=1"
```

- 支持使用 `-o/--output` 导出同样内容到文本文件
- 数据行格式：单文件模式格式为`"文件路径" "下载直链"`；文件夹模式格式为`编号 "文件路径" "下载直链"`
- 文件夹模式默认递归所有子目录

## 项目结构

```text
.
├── main.py
├── config.py
├── requirements.txt
└── core/
	├── __init__.py
	└── directory_traverser.py
```

## 常见错误

- 链接解析失败：链接格式不合法，或不是 `cloud.tsinghua.edu.cn` 域名
- 获取文件列表失败：分享失效、需要密码，或网络/API 异常

## 说明

- 依赖 `requests`
- 已在 Python 3.7.0 测试可用
