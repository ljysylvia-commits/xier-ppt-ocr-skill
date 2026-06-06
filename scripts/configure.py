#!/usr/bin/env python3
"""创建、查看或重置 Skill 运行配置。"""
import argparse
import json
import os
from datetime import datetime


ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONFIG_PATH = os.path.join(ROOT, ".skill_config.json")
VALID_OCR_MODES = {"api", "agent"}


class ChineseHelpFormatter(argparse.HelpFormatter):
    def add_usage(self, usage, actions, groups, prefix=None):
        return super().add_usage(usage, actions, groups, prefix or "用法: ")


def _load():
    if not os.path.exists(CONFIG_PATH):
        return {}
    with open(CONFIG_PATH, encoding="utf-8") as f:
        return json.load(f)


def _write(data):
    with open(CONFIG_PATH, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write("\n")


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="配置 PPT 照片 OCR Skill",
        add_help=False,
        formatter_class=ChineseHelpFormatter,
    )
    parser._optionals.title = "选项"
    parser.add_argument("-h", "--help", action="help", help="显示帮助并退出")
    parser.add_argument("--ocr-mode", choices=sorted(VALID_OCR_MODES))
    parser.add_argument("--show", action="store_true", help="显示当前配置")
    parser.add_argument("--reset", action="store_true", help="移除本地配置")
    args = parser.parse_args(argv)

    if args.reset:
        if os.path.exists(CONFIG_PATH):
            os.remove(CONFIG_PATH)
        print(json.dumps({"config_exists": False, "reset": True}, ensure_ascii=False, indent=2))
        return 0

    if args.ocr_mode:
        data = {
            "ocr_mode": args.ocr_mode,
            "configured_at": datetime.now().isoformat(timespec="seconds"),
        }
        _write(data)
        print(json.dumps({"config_exists": True, **data}, ensure_ascii=False, indent=2))
        return 0

    if args.show:
        data = _load()
        if not data:
            print(json.dumps({"config_exists": False}, ensure_ascii=False, indent=2))
        else:
            print(json.dumps({"config_exists": True, **data}, ensure_ascii=False, indent=2))
        return 0

    parser.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
