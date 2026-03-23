#!/usr/bin/env python3
"""
一键启动脚本：检测环境、创建虚拟环境、安装依赖、启动UI
"""
import os
import sys
import subprocess

def run(cmd, shell=False):
    """运行命令"""
    return subprocess.run(cmd, shell=shell, capture_output=False) if not shell else os.system(cmd)

def main():
    project_dir = os.path.dirname(os.path.abspath(__file__))
    os.chdir(project_dir)
    
    venv_dir = ".venv"
    if sys.platform == "win32":
        python_exe = os.path.join(venv_dir, "Scripts", "python.exe")
        pip_exe = os.path.join(venv_dir, "Scripts", "pip.exe")
    else:
        python_exe = os.path.join(venv_dir, "bin", "python")
        pip_exe = os.path.join(venv_dir, "bin", "pip")
    
    # 如果虚拟环境不存在，创建它
    if not os.path.exists(venv_dir):
        print("[1/3] 创建虚拟环境...")
        run([sys.executable, "-m", "venv", venv_dir])
    
    # 安装/升级依赖
    print("[2/3] 安装依赖...")
    run([python_exe, "-m", "pip", "install", "--upgrade", "pip"])
    run([python_exe, "-m", "pip", "install", "-r", "requirements.txt"])
    
    # 启动UI
    print("[3/3] 启动应用...")
    run([python_exe, "ui_app.py"])

if __name__ == "__main__":
    main()
