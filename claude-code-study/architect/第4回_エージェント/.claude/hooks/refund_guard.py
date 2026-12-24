"""返金の前に必ず動くフック。上限を超える返金を止める。

終了コード 2 で終わると、Claude Code はツールの実行を止め、
標準エラーに書いた文を Claude に渡す。
"""
import json
import sys

LIMIT_YEN = 50_000


def main():
    sys.stdin.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    call = json.load(sys.stdin)
    amount = call["tool_input"]["amount_yen"]
    if amount > LIMIT_YEN:
        print(
            f"{LIMIT_YEN:,}円を超える返金は担当者の承認が必要。返金はせず、"
            "顧客ID・注文番号・金額・理由・おすすめの対応をまとめて、担当者への引き継ぎ文を書く。",
            file=sys.stderr,
        )
        sys.exit(2)


if __name__ == "__main__":
    main()
