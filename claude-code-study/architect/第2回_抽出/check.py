"""抽出結果を確かめる。使い方： python3 check.py 結果.json"""
import datetime
import json
import sys
from pathlib import Path

HERE = Path(__file__).parent


def problems(row, schema):
    """1件分の問題点を日本語の文で返す。"""
    found = []
    names = {"string": str, "integer": int, "boolean": bool, "null": type(None)}
    for key in schema["required"]:
        if key not in row:
            found.append(f"{key} がない")
    for key, value in row.items():
        rule = schema["properties"].get(key)
        if rule is None:
            found.append(f"{key} は決めた項目にない")
            continue
        kinds = rule["type"] if isinstance(rule["type"], list) else [rule["type"]]
        if type(value) not in [names[k] for k in kinds]:
            found.append(f"{key} の型が違う（{value!r}）")
        elif "enum" in rule and value not in rule["enum"]:
            found.append(f"{key} の値が選択肢にない（{value!r}）")
    if found:
        return found

    # ここから下は、形が正しくても起きる「意味」の間違い
    for key in ("issued_on", "due_on"):
        if row[key] is not None:
            try:
                datetime.datetime.strptime(row[key], "%Y-%m-%d")
            except ValueError:
                found.append(f"{key} が YYYY-MM-DD の日付でない（{row[key]}）")
    stated, calculated = row["stated_total"], row["calculated_total"]
    differs = stated is not None and calculated is not None and stated != calculated
    if differs != row["conflict_detected"]:
        found.append(f"conflict_detected が合計と合わない（記載 {stated} / 計算 {calculated}）")
    if row["doc_type"] in ("other", "unclear") and not row["doc_type_detail"]:
        found.append("doc_type_detail に説明がない")
    return found


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    schema = json.loads((HERE / "schema.json").read_text(encoding="utf-8"))
    rows = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    bad = 0
    for row in rows:
        found = problems(row, schema)
        bad += bool(found)
        print(("NG" if found else "OK"), row.get("file", "?"), *found, sep="  ")
    expected = {p.name for p in (HERE / "請求書").glob("*.txt")}
    missing = expected - {r.get("file") for r in rows}
    if missing:
        print("NG  結果にない書類:", "、".join(sorted(missing)))
    sys.exit(1 if bad or missing else 0)


if __name__ == "__main__":
    main()
