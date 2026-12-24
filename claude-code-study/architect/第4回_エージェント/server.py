"""勉強会用の問い合わせ窓口サーバー（MCP）。Python 標準ライブラリだけで動く。

顧客・注文・返金はすべて架空で、返金しても何も起きない。
"""
import json
import sys

CUSTOMERS = {
    "C-101": {"customer_id": "C-101", "name": "山田 花子", "email": "hanako@example.com"},
    "C-102": {"customer_id": "C-102", "name": "山田 花子", "email": "yamada.h@example.com"},
    "C-103": {"customer_id": "C-103", "name": "井上 健", "email": "inoue@example.com"},
}
ORDERS = {
    "A-5001": {"order_id": "A-5001", "customer_id": "C-103", "item": "コーヒーメーカー", "total_yen": 12800, "status": "配達済み"},
    "A-5002": {"order_id": "A-5002", "customer_id": "C-101", "item": "ソファ", "total_yen": 68000, "status": "配達済み"},
    "A-5003": {"order_id": "A-5003", "customer_id": "C-102", "item": "電気ケトル", "total_yen": 6400, "status": "発送準備中"},
}


def text_input(name, description):
    return {"type": "object", "properties": {name: {"type": "string", "description": description}}, "required": [name]}


TOOLS = [
    {
        "name": "get_customer",
        "description": (
            "顧客を氏名またはメールアドレスで探し、一致した全員の顧客ID・氏名・メールアドレスを返す。"
            "本人確認のために使う。同姓同名がいると複数件返るので、その場合は選ばずにメールアドレスを尋ねる。"
            "注文番号では探せない。注文の内容や配送状況を知りたいときは lookup_order を使う。"
        ),
        "inputSchema": text_input("query", "氏名（例：井上 健）またはメールアドレス（例：inoue@example.com）"),
        "annotations": {"readOnlyHint": True},
    },
    {
        "name": "lookup_order",
        "description": (
            "注文番号（A- で始まる番号。例：A-5001）から、商品・税込金額・配送状況・注文した人の顧客IDを返す。"
            "「注文 A-5001 はどうなった？」のように注文番号が分かっているときに使う。"
            "氏名やメールアドレスでは探せない。人を探すときは get_customer を使う。"
        ),
        "inputSchema": text_input("order_id", "注文番号。A- と数字4桁（例：A-5001）"),
        "annotations": {"readOnlyHint": True},
    },
    {
        "name": "process_refund",
        "description": (
            "注文を返金する。取り消せない。get_customer で本人を確認し、lookup_order で注文がその人のものだと"
            "確かめたあとにだけ使う。返金額は注文の税込金額を超えられない。"
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "customer_id": {"type": "string", "description": "get_customer で確認した顧客ID（例：C-103）"},
                "order_id": {"type": "string", "description": "注文番号（例：A-5001）"},
                "amount_yen": {"type": "integer", "description": "返金額（円）"},
            },
            "required": ["customer_id", "order_id", "amount_yen"],
        },
    },
]


class ToolError(Exception):
    """ツールの失敗。種類と、やり直す意味があるかを Claude に伝える。"""

    def __init__(self, category, retryable, message):
        super().__init__(message)
        self.body = {"errorCategory": category, "isRetryable": retryable, "message": message}


def get_customer(query):
    found = [c for c in CUSTOMERS.values() if query in (c["name"], c["email"])]
    return {"count": len(found), "customers": found}


def lookup_order(order_id):
    if order_id == "A-9999":
        raise ToolError("transient", True, "注文システムが応答しない。少し待ってもう一度呼ぶ。")
    if not order_id.startswith("A-"):
        raise ToolError("validation", False, f"「{order_id}」は注文番号の形ではない。A- と数字4桁で指定する。")
    order = ORDERS.get(order_id)
    return {"count": 1 if order else 0, "orders": [order] if order else []}


def process_refund(customer_id, order_id, amount_yen):
    order = ORDERS.get(order_id)
    if order is None or order["customer_id"] != customer_id:
        raise ToolError("validation", False, "この顧客の注文ではない。顧客IDと注文番号を確かめる。")
    if not 0 < amount_yen <= order["total_yen"]:
        raise ToolError("business", False, f"返金できるのは1円から{order['total_yen']:,}円まで。")
    return {"result": "返金を受け付けた（練習用のため実際には何も起きない）", "order_id": order_id, "amount_yen": amount_yen}


HANDLERS = {"get_customer": get_customer, "lookup_order": lookup_order, "process_refund": process_refund}


def call_tool(params):
    name, arguments = params.get("name"), params.get("arguments") or {}
    try:
        if name not in HANDLERS:
            raise ToolError("validation", False, f"{name} というツールはない。")
        try:
            body, failed = HANDLERS[name](**arguments), False
        except TypeError as error:
            raise ToolError("validation", False, f"入力が合わない：{error}") from error
    except ToolError as error:
        body, failed = error.body, True
    return {"content": [{"type": "text", "text": json.dumps(body, ensure_ascii=False)}], "isError": failed}


def handle(method, params):
    if method == "initialize":
        return {
            "protocolVersion": params.get("protocolVersion", "2025-06-18"),
            "capabilities": {"tools": {}},
            "serverInfo": {"name": "madoguchi", "version": "1.0.0"},
        }
    if method == "ping":
        return {}
    if method == "tools/list":
        return {"tools": TOOLS}
    if method == "tools/call":
        return call_tool(params)
    raise LookupError(method)


def main():
    # Windows でも日本語が壊れないように、入出力を UTF-8 にそろえる
    sys.stdin.reconfigure(encoding="utf-8")
    sys.stdout.reconfigure(encoding="utf-8")
    for line in sys.stdin:
        if not line.strip():
            continue
        message = json.loads(line)
        if "id" not in message:
            continue  # 通知には返事をしない
        reply = {"jsonrpc": "2.0", "id": message["id"]}
        try:
            reply["result"] = handle(message["method"], message.get("params") or {})
        except LookupError:
            reply["error"] = {"code": -32601, "message": "Method not found"}
        print(json.dumps(reply, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
