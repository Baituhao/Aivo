"""
Aivo 一键安装脚本
用法：
    python setup.py          # 在当前 Python 环境安装
    python setup.py --check  # 仅检查依赖，不安装
"""

import sys
import os
import subprocess
import shutil
from pathlib import Path

# ── 颜色输出 ──────────────────────────────────────────────────────────────────
def _c(code, text):
    return f"\033[{code}m{text}\033[0m" if sys.platform != "win32" or os.environ.get("TERM") else text

OK   = lambda t: print(_c("32",   f"  [OK]  {t}"))
WARN = lambda t: print(_c("33",   f"  [!!]  {t}"))
ERR  = lambda t: print(_c("31",   f"  [XX]  {t}"))
INFO = lambda t: print(_c("36",   f"  -->   {t}"))
HEAD = lambda t: print(_c("1;35", f"\n{'='*52}\n  {t}\n{'='*52}"))


# ── 依赖列表 ──────────────────────────────────────────────────────────────────
REQUIREMENTS = [
    ("openai",            "openai>=1.12.0"),
    ("requests",          "requests>=2.31.0"),
    ("aiohttp",           "aiohttp>=3.9.0"),
    ("whisper",           "openai-whisper>=20231117"),
    ("edge_tts",          "edge-tts>=6.1.9"),
    ("pygame",            "pygame>=2.5.2"),
    ("webrtcvad",         "webrtcvad>=2.0.10"),
    ("pyaudio",           "pyaudio>=0.2.14"),
    ("PyQt6",             "PyQt6>=6.6.0"),
    ("PyQt6.QtWebEngineWidgets", "PyQt6-WebEngine>=6.6.0"),
    ("dotenv",            "python-dotenv>=1.0.0"),
    ("yaml",              "PyYAML>=6.0.1"),
    ("loguru",            "loguru>=0.7.2"),
    ("numpy",             "numpy>=1.24.0"),
    ("scipy",             "scipy>=1.11.0"),
]

# pyaudio 在 Windows 上推荐用 pipwin 安装
PYAUDIO_FALLBACK = [
    "pipwin", "pyaudio"   # 先装 pipwin，再用 pipwin install pyaudio
]


def _pip(args: list[str]) -> bool:
    result = subprocess.run(
        [sys.executable, "-m", "pip"] + args,
        capture_output=True, text=True
    )
    return result.returncode == 0


def check_import(module: str) -> bool:
    import importlib
    try:
        importlib.import_module(module)
        return True
    except ImportError:
        return False


def install_package(pip_spec: str, module: str) -> bool:
    INFO(f"安装 {pip_spec} …")
    ok = _pip(["install", pip_spec, "--quiet"])
    if ok:
        OK(pip_spec)
    else:
        ERR(f"安装失败：{pip_spec}")
    return ok


def install_pyaudio_windows() -> bool:
    """Windows 上先尝试直接 pip，失败再走 pipwin。"""
    if _pip(["install", "pyaudio", "--quiet"]):
        OK("pyaudio")
        return True
    WARN("直接安装 pyaudio 失败，尝试 pipwin…")
    _pip(["install", "pipwin", "--quiet"])
    result = subprocess.run(
        [sys.executable, "-m", "pipwin", "install", "pyaudio"],
        capture_output=True, text=True
    )
    if result.returncode == 0:
        OK("pyaudio (via pipwin)")
        return True
    ERR("pyaudio 安装失败，请手动安装：https://www.lfd.uci.edu/~gohlke/pythonlibs/#pyaudio")
    return False


# ── 检查 .env ────────────────────────────────────────────────────────────────
def check_env_file():
    HEAD("检查配置文件")
    base = Path(__file__).parent
    env_file = base / ".env"
    example  = base / ".env.example"

    if env_file.exists():
        content = env_file.read_text(encoding="utf-8")
        if "your_api_key_here" in content or "AI_API_KEY" not in content:
            WARN(".env 文件存在，但 API Key 尚未填写")
            INFO("请编辑 .env，填入你的 AI_API_KEY")
        else:
            OK(".env 配置已就绪")
    else:
        if example.exists():
            shutil.copy(example, env_file)
            WARN(f"已从 .env.example 生成 .env，请填写 AI_API_KEY")
        else:
            WARN(".env 文件不存在，请参考 README.md 创建")


# ── 主流程 ────────────────────────────────────────────────────────────────────
def main():
    check_only = "--check" in sys.argv

    HEAD("Aivo 环境检查" + (" (仅检查，不安装)" if check_only else " & 安装"))

    # Python 版本
    INFO(f"Python {sys.version.split()[0]}  |  {sys.executable}")
    if sys.version_info < (3, 10):
        ERR("需要 Python 3.10+，当前版本过低")
        sys.exit(1)
    OK("Python 版本满足要求")

    # conda 环境提示
    conda_env = os.environ.get("CONDA_DEFAULT_ENV", "")
    if conda_env:
        OK(f"conda 环境：{conda_env}")
        if conda_env != "aivo":
            WARN(f"当前 conda 环境是 '{conda_env}'，推荐在 'aivo' 环境中运行")
    else:
        WARN("未检测到 conda 环境，建议先执行：conda activate aivo")

    HEAD("依赖检查" + ("" if check_only else " & 安装"))

    missing = []
    for module, pip_spec in REQUIREMENTS:
        if check_import(module):
            OK(f"{pip_spec.split('>=')[0]:30s} 已安装")
        else:
            WARN(f"{pip_spec.split('>=')[0]:30s} 未安装")
            missing.append((module, pip_spec))

    if check_only:
        if missing:
            print(f"\n共 {len(missing)} 个包未安装，运行 `python setup.py` 安装。")
        else:
            print("\n所有依赖已就绪！")
        check_env_file()
        return

    if not missing:
        OK("所有依赖已就绪，无需安装")
    else:
        INFO(f"开始安装 {len(missing)} 个缺失包…")
        failed = []
        for module, pip_spec in missing:
            pkg_name = pip_spec.split(">=")[0].lower()
            if pkg_name == "pyaudio" and sys.platform == "win32":
                if not install_pyaudio_windows():
                    failed.append(pip_spec)
            else:
                if not install_package(pip_spec, module):
                    failed.append(pip_spec)

        if failed:
            ERR(f"以下包安装失败，请手动处理：")
            for f in failed:
                print(f"    pip install {f}")
        else:
            OK("全部依赖安装完成")

    check_env_file()

    HEAD("完成")
    print("  启动命令：")
    print("    conda activate aivo")
    print("    cd src")
    print("    python main.py")
    print()


if __name__ == "__main__":
    main()
