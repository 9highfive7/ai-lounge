"""発展の解答例。上限に加えて、本人確認が済むまで返金を止める。

同じファイルを2か所で使う。
- get_customer のあと（PostToolUse）：1人に絞れたら、その顧客IDを記録する
- process_refund の前（PreToolUse）：記録がなければ止める
"""
import json
import re
import sys
import tempfile
from pathlib import Path

LIMIT_YEN = 50_000


def stop(message):
    print(message, file=sys.stderr)
    sys.exit(2)


def record_path(session_id):
    safe = re.sub(r"[^A-Za-z0-9-]", "_", session_id)
    return Path(tempfile.gettempdir()) / f"madoguchi_verified_{safe}.txt"


def main():
    sys.stdin.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    call = json.load(sys.stdin)
    record = record_path(call["session_id"])

    if call["hook_event_name"] == "PostToolUse":
        # 結果の包み方は版で変わりうるので、文字列にしてから顧客IDを拾う
        ids = set(re.findall(r"C-\d{3}", json.dumps(call["tool_response"], ensure_ascii=False)))
        if len(ids) == 1:
            with record.open("a", encoding="utf-8") as file:
                file.write(ids.pop() + "\n")
        return

    refund = call["tool_input"]
    verified = record.read_text(encoding="utf-8").split() if record.exists() else []
    if refund["customer_id"] not in verified:
        stop("本人確認が済んでいない。先に get_customer で1人に絞り込む。")
    if refund["amount_yen"] > LIMIT_YEN:
        stop(
            f"{LIMIT_YEN:,}円を超える返金は担当者の承認が必要。返金はせず、"
            "顧客ID・注文番号・金額・理由・おすすめの対応をまとめて、担当者への引き継ぎ文を書く。"
        )


if __name__ == "__main__":
    main()
