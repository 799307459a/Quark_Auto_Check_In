"""把 GitHub Actions 的签到结果推送到手机。

支持渠道（配置任意一个即可，优先级从上到下）：
  SERVERCHAN_KEY  Server酱 SendKey   -> 微信
  PUSHPLUS_TOKEN  PushPlus token     -> 微信
  NOTIFY_WEBHOOK  群机器人 webhook   -> 钉钉/飞书/企业微信/Bark

可选仓库变量：
  NOTIFY_TYPE  dingtalk(默认) / feishu / wecom / bark
  NOTIFY_ON    always(默认) / failure

任何通知失败都不会让签到工作流变红。
"""
from __future__ import annotations

import json
import os
import re
import urllib.parse
import urllib.request

RESULTS = re.compile(r"签到|账号|容量|失败|错误|凭证|异常")


def env(name: str) -> str:
    return (os.environ.get(name) or "").strip()


def post_json(url: str, payload: dict) -> str:
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(
        url, data=data, headers={"Content-Type": "application/json"}, method="POST"
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        return resp.read().decode("utf-8", "ignore")[:200]


def collect_detail(ok: bool) -> str:
    lines: list[str] = []
    if os.path.exists("signin.log"):
        with open("signin.log", encoding="utf-8", errors="ignore") as fh:
            for raw in fh:
                text = raw.strip()
                if not text or text.startswith("----"):
                    continue
                if RESULTS.search(text):
                    lines.append(text)
    if lines:
        return "\n".join(lines[-8:])
    return "签到成功，详情见日志" if ok else "签到失败，详情见日志"


def main() -> int:
    outcome = env("OUTCOME") or "unknown"
    ok = outcome == "success"
    today = env("TODAY")
    run_url = env("RUN_URL")
    notify_on = (env("NOTIFY_ON") or "always").lower()

    if notify_on == "failure" and ok:
        print("NOTIFY_ON=failure 且本次签到成功，跳过通知。")
        return 0

    title = f"夸克签到{'成功' if ok else '失败'} · {today}"
    content = f"{collect_detail(ok)}\n\n日志：{run_url}"

    serverchan = env("SERVERCHAN_KEY")
    pushplus = env("PUSHPLUS_TOKEN")
    webhook = env("NOTIFY_WEBHOOK")
    ntype = (env("NOTIFY_TYPE") or "dingtalk").lower()

    if not (serverchan or pushplus or webhook):
        print("未配置任何通知渠道（SERVERCHAN_KEY / PUSHPLUS_TOKEN / NOTIFY_WEBHOOK），跳过。")
        return 0

    try:
        if serverchan:
            body = urllib.parse.urlencode({"title": title, "desp": content}).encode()
            req = urllib.request.Request(
                f"https://sctapi.ftqq.com/{serverchan}.send", data=body, method="POST"
            )
            with urllib.request.urlopen(req, timeout=20) as resp:
                print("Server酱:", resp.read().decode("utf-8", "ignore")[:200])
        elif pushplus:
            print("PushPlus:", post_json(
                "https://www.pushplus.plus/send",
                {"token": pushplus, "title": title, "content": content, "template": "txt"},
            ))
        elif ntype == "feishu":
            print("飞书:", post_json(webhook, {"msg_type": "text", "content": {"text": f"{title}\n{content}"}}))
        elif ntype == "wecom":
            print("企业微信:", post_json(webhook, {"msgtype": "text", "text": {"content": f"{title}\n{content}"}}))
        elif ntype == "bark":
            url = webhook.rstrip("/") + "/" + urllib.parse.quote(title) + "/" + urllib.parse.quote(content[:300])
            with urllib.request.urlopen(url, timeout=20) as resp:
                print("Bark:", resp.read().decode("utf-8", "ignore")[:200])
        else:
            print("钉钉:", post_json(webhook, {"msgtype": "text", "text": {"content": f"{title}\n{content}"}}))
    except Exception as exc:  # 通知失败不影响签到结果
        print(f"通知发送失败（不影响签到）：{type(exc).__name__}: {exc}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
