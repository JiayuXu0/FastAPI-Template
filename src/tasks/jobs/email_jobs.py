"""邮件类任务示例。

注意：args/kwargs/return 走 msgpack 序列化，不要传 ORM 实例 / Pydantic 模型 / datetime。
传 ID 让任务自己重新查 DB；时间用 ISO 字符串。
"""

from __future__ import annotations

import asyncio
import os

from log import logger
from tasks.jobs.sequenzy import send_via_sequenzy


async def send_email_task(
    ctx: dict,
    to: str,
    subject: str,
    body: str,
) -> dict:
    """发送邮件。默认仅记录日志；设置 EMAIL_PROVIDER=sequenzy（或 SEQUENZY_API_KEY）时调用 Sequenzy HTTP API。

    抛异常时 arq 自动重试（max_tries 在 WorkerSettings 中配置，默认 5、指数退避）。
    """
    logger.info(
        f"[arq job_id={ctx.get('job_id')} try={ctx.get('job_try')}] "
        f"send email to={to} subject={subject!r}"
    )

    provider = (os.getenv("EMAIL_PROVIDER") or "").strip().lower()
    api_key = (os.getenv("SEQUENZY_API_KEY") or "").strip()
    use_sequenzy = provider == "sequenzy" or (not provider and bool(api_key))

    if use_sequenzy:
        if not api_key:
            raise RuntimeError("SEQUENZY_API_KEY is required when EMAIL_PROVIDER=sequenzy")
        sender = (os.getenv("SEQUENZY_FROM") or os.getenv("EMAIL_FROM") or "").strip()
        if not sender:
            raise RuntimeError("SEQUENZY_FROM or EMAIL_FROM is required for Sequenzy")
        res = await asyncio.to_thread(
            send_via_sequenzy,
            api_key=api_key,
            sender=sender,
            to=to,
            subject=subject,
            body=body,
            api_url=os.getenv("SEQUENZY_API_URL"),
        )
        return {
            "to": to,
            "subject": subject,
            "status": "sent",
            "provider": "sequenzy",
            "email_send_id": res.get("emailSendId"),
        }

    return {"to": to, "subject": subject, "status": "sent"}
