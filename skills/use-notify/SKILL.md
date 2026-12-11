---
name: use-notify
description: "当需要用 use-notify 给 Python 任务或服务加通知、在 Bark/Ding/WeChat/Email/Ntfy 等渠道间做选择、配置动态凭据和重试，或排查 @notify 与 publish 失败时使用；覆盖 useNotify、useNotifyChannel、@notify、RetryConfig 和 NotificationPublishError 的真实 API 与常见坑。"
---

<!-- 可复用模板：保留下面 10 个二级标题，替换包名、版本、API 事实与示例即可。 -->

# use-notify

基准版本：**use-notify 0.5.0**（tag `0.5.0`，对应 2026-12-11 的 `main`）。Python 下限 **3.11**。
本文件以仓库 `src/`、`pyproject.toml`、README 和 `tests/` 为准；示例使用可注入的测试渠道或只验证构造、格式化与导入，不发送真实外部通知。

## When to use / When not to use

**适合使用：**

- 给同步或异步任务发送成功/失败通知，并希望多渠道共用同一套发布逻辑。
- 已经有 Bark、钉钉、企业微信、飞书、邮件、Chanify、Ntfy、PushDeer 或 PushOver webhook/凭据。
- 需要动态读取 `token`、`topic`、`user` 等凭据，而不是把过期密钥写进配置。
- 希望在函数周围声明式发送通知，并把业务异常继续抛给调用方。

**不适合使用：**

- 需要内置消息队列、持久化投递、失败消息落盘或跨进程至少一次投递：库没有提供这些能力。
- 需要供应商签名、OAuth 自动刷新线程、富媒体上传或模板管理：库只发送当前实现的 webhook/SMTP 请求。
- 希望装饰器里的通知失败改变业务结果：装饰器会记录通知失败，但继续返回业务结果或重新抛出业务异常。
- 需要同步阻塞式重试且不能接受 `time.sleep`：同步 `publish` 的重试延迟会阻塞当前线程。

## Install & prerequisites

```bash
pip install use-notify
```

预期：`pip show use-notify` 显示 `0.5.0`。运行时依赖只有 `httpx` 和 `usepy>=0.4.0`；没有可选 extras，所有渠道类都随主包导入。

| 依赖 | 用途 |
| --- | --- |
| `httpx` | HTTP 渠道同步/异步请求 |
| `usepy>=0.4.0` | `AdDict` 配置访问和动态凭据解析 |
| Python | `>=3.11,<4.0` |

渠道前置条件：

- HTTP 渠道需要可访问的供应商 URL、webhook key 或 token；自建服务可用 `base_url` 覆盖支持该字段的服务。
- Email 构造时必须有 `server`、`username`、`password`、`from_email` 和有效 `port`；发送前还要提供 `to_emails`。
- Ntfy 构造时必须有非空 `topic`；PushDeer 构造时不校验，发送时必须能解析出非空 `token`。
- 不确定供应商时使用 `useNotifyChannel.Console()`，示例即可运行且不产生网络请求。

## Quick start

```python
# file: quickstart.py
from use_notify import useNotify, useNotifyChannel


class RecordingChannel(useNotifyChannel.BaseChannel):
    def __init__(self):
        super().__init__({})
        self.messages = []

    def send(self, content, title=None):
        self.messages.append(("sync", title, content))

    async def send_async(self, content, title=None):
        self.messages.append(("async", title, content))


channel = RecordingChannel()
notify = useNotify([channel])
notify.publish("Production release successful", title="Deploy done")

print(notify.channels)
print(channel.messages)
```

预期输出：

- 第一行是 `(RecordingChannel(...),)`；`Publisher.add()` 会把新渠道追加到这个元组。
- 第二行是 `[("sync", "Deploy done", "Production release successful")]`。

最简发布 API 是 `publish(content, title=None)` 和 `await publish_async(content, title=None)`。`useNotify([])` 没有渠道时调用发布方法不会报错，也不会发送内容。

## Decorator

顶层装饰器工厂签名为：

```python
notify(
    notify_instance=None,
    title=None,
    success_template=None,
    error_template=None,
    notify_on_success=True,
    notify_on_error=True,
    include_args=False,
    include_result=False,
    timeout=None,
    max_retries=None,
    retry_delay=None,
    retry_backoff=None,
    retriable_exceptions=None,
)
```

- 必须写成 `@notify(...)`；直接写 `@notify` 会把函数传给 `notify_instance` 形参并在校验时抛 `NotifyConfigError`。
- 同步和异步函数都会保留原函数名与文档；异步包装函数返回协程并由调用方 `await`。
- `notify_instance` 在**调用时**解析：显式实例优先，否则取当前上下文默认实例，最后创建空 `Notify()` 并只警告一次。
- 默认实例存在 `ContextVar` 中，线程和异步任务可以分别设置；它不是进程级单例。
- 装饰器内部的通知发送失败只记录 warning，不会吞掉或改写业务结果；业务异常仍会重新抛出。
- `notify_on_success=False` 与 `notify_on_error=False` 不能同时设置，装饰时抛 `NotifyConfigError`。
- 重试参数只是临时覆盖：发送时会基于原实例的渠道和重试配置创建新 `Notify`，不修改被装饰的实例。

```python
# file: decorator.py
from use_notify import notify, useNotify, useNotifyChannel


class RecordingChannel(useNotifyChannel.BaseChannel):
    def __init__(self):
        super().__init__({})
        self.messages = []

    def send(self, content, title=None):
        self.messages.append(("sync", title, content))

    async def send_async(self, content, title=None):
        self.messages.append(("async", title, content))


recorder = RecordingChannel()
notifications = useNotify([recorder])


@notify(
    notify_instance=notifications,
    title="Data sync",
    success_template="✅ {function_name} completed in {execution_time:.2f}s",
    error_template="❌ {function_name} failed: {error_message}",
    include_result=True,
    max_retries=1,
    retry_delay=0.01,
)
def sync_data():
    return {"status": "ok"}


result = sync_data()
print(result, recorder.messages)
print(notifications.retry_config.max_retries)
```

预期输出：

- `{'status': 'ok'} [('sync', 'Data sync', '✅ sync_data completed in 0.00s\n📋 返回结果: {\'status\': \'ok\'}')]`（耗时随机器变化）。
- `0` —— 装饰器重试覆盖没有改回原实例。

成功模板可用的变量包括 `function_name`、`execution_time`、`start_time`、`end_time` 和 `current_time`；设置 `include_args=True` 后增加 `args`、`kwargs`、`args_str` 和 `kwargs_str`；设置 `include_result=True` 后增加 `result` 和 `result_str`。错误模板额外可用 `error_message`。参数和结果会安全序列化并截断到 200 字符。

## Application integration context

选择集成边界时先区分两种失败语义：

| 场景 | 推荐 API | 失败行为 |
| --- | --- | --- |
| 脚本、队列 worker、调度任务 | 直接 `publish` / `publish_async` | 渠道失败会抛出原始异常或聚合异常。 |
| 函数成功/失败告警 | `@notify(...)` | 业务异常继续抛出；通知异常只记录 warning。 |
| 同一请求或任务里替换通知目标 | `set_default_notify_instance(...)` | 当前执行上下文隔离，不会跨线程/任务共享。 |

应用生命周期示例：

```python
# file: application_context.py
from use_notify import clear_default_notify_instance, notify, set_default_notify_instance, useNotify, useNotifyChannel


class RecordingChannel(useNotifyChannel.BaseChannel):
    def __init__(self):
        super().__init__({})
        self.messages = []

    def send(self, content, title=None):
        self.messages.append(("sync", title, content))

    async def send_async(self, content, title=None):
        self.messages.append(("async", title, content))


def run_batch(notifier):
    set_default_notify_instance(notifier)
    try:
        @notify(title="Batch job", notify_on_success=False)
        def work():
            raise RuntimeError("check batch")

        try:
            work()
        except RuntimeError:
            pass
    finally:
        clear_default_notify_instance()


recorder = RecordingChannel()
run_batch(useNotify([recorder]))
print(recorder.messages)
```

预期输出是一组同步消息，形如 `[("sync", "Batch job", '❌ work failed...')]`；错误详情包含 `check batch`，且调用方收到的是被重新抛出后被示例捕获的 `RuntimeError`。若被装饰函数是协程，对应记录会变为 `async`，因为装饰器会走 `send_async`。

异步应用注意事项：

- 被 `@notify` 装饰的同步函数仍在事件循环线程里直接执行；CPU 或 I/O 阻塞会阻塞 loop。要把业务函数放进线程池，应先包装业务执行，再让异步包装器触发通知。
- 装饰异步函数时，`publish_async` 会在事件循环中并发调用各渠道的 `send_async`。
- `timeout` 是通知发送超时，不是业务函数超时。异步发送用 `asyncio.wait_for` 取消等待；同步发送在固定 4 个后台 worker 上等待，超时后返回但无法终止已经开始的发送。
- 超时同步通知共用最多 4 个 worker；第 5 个并发通知立即超时。对高并发服务应优先使用异步函数、异步渠道调用或控制并发。

## Notification channels

所有 HTTP 渠道继承同一个实现：同步调用 `send(content, title=None)`，异步调用 `await send_async(content, title=None)`。供应商 HTTP 状态错误抛 `httpx.HTTPStatusError`；HTTP 成功但业务字段失败时抛 `use_notify.channels.ProviderResponseError`。

| 渠道类 | 构造 | 端点/方法 | 关键配置 |
| --- | --- | --- | --- |
| `Console(config=None)` | `Console()` | 打印；无网络 | 无必填项，适合测试和演示。 |
| `Bark(config)` | `Bark({"token": "...", "base_url": "...", "sound": "...", "group": "...", "url": "...", "badge": 1, "icon": "..."})` | `POST {base_url}/<token>`，默认 `https://api.day.app`；JSON | 必填 `token`；高级字段非空才写入 payload。 |
| `Chanify(config)` | `Chanify({"token": "...", "base_url": "..."})` | `POST {base_url}/v1/sender/<token>`，默认 `https://api.chanify.net`；form data | 必填 `token`；标题和正文合并成 `text`。 |
| `Ding(config)` | `Ding({"token": "...", "at_all": True, "at_mobiles": ["..."], "at_user_ids": ["..."]})` | `POST https://oapi.dingtalk.com/robot/send?access_token=<token>`；JSON | 必填 `token`；正文作为 markdown。 |
| `Feishu(config)` | `Feishu({"token": "...", "at_all": True, "at_user_ids": ["..."]})` | `POST https://open.feishu.cn/open-apis/bot/v2/hook/<token>`；JSON | 必填 `token`；正文为 text。 |
| `WeChat(config)` | `WeChat({"token": "...", "mentioned_list": ["all"], "mentioned_mobile_list": ["..."]})` | `POST https://qyapi.weixin.qq.com/cgi-bin/webhook/send?key=<token>`；JSON | 必填 `token`；`WeCom = WeChat` 是别名。 |
| `Email(config)` | `Email({"server": "...", "port": 465, "username": "...", "password": "...", "from_email": "...", "to_emails": ["..."]})` | SMTP/SMTP_SSL；465 默认 SSL，587 默认 STARTTLS | 构造必填 server、port、username、password、from_email；发送需要 `to_emails`。 |
| `Ntfy(config)` | `Ntfy({"topic": "...", "base_url": "...", "priority": 4, "tags": ["..."], "click": "...", "attach": "...", "actions": [...]})` | `POST {base_url}/<topic>`，默认 `https://ntfy.sh`；JSON | 构造必填非空 `topic`。 |
| `PushDeer(config)` | `PushDeer({"token": "...", "base_url": "...", "type": "markdown"})` | `GET {base_url}/message/push`，默认 `https://api2.pushdeer.com`；query params | 发送必填 `token`；type 支持 text、markdown、image。 |
| `PushOver(config)` | `PushOver({"token": "...", "user": "..."} )` | `POST https://api.pushover.net/1/messages.json`；form data | 必填 `token` 和 `user`。 |

`from_settings` 用内置注册表解析渠道名，大小写不敏感；当前支持的 key 是 `bark`、`chanify`、`console`、`ding`、`email`、`feishu`、`ntfy`、`pushdeer`、`pushover`、`wechat` 和 `wecom`。未知 key 立即抛 `ValueError`。

```python
# file: settings_and_dynamic_credentials.py
from use_notify import useNotify, useNotifyChannel


def current_token():
    return "runtime-token"


settings = {
    "CONSOLE": {},
    "Bark": {"token": current_token},
    "PushOver": {"token": current_token, "user": lambda: "runtime-user"},
}
notifications = useNotify.from_settings(settings)

assert len(notifications.channels) == 3
assert isinstance(notifications.channels[0], useNotifyChannel.Console)
assert isinstance(notifications.channels[1], useNotifyChannel.Bark)
assert isinstance(notifications.channels[2], useNotifyChannel.PushOver)
print("from_settings and dynamic credential config OK")
```

预期输出：`from_settings and dynamic credential config OK`。这个示例只构造渠道，不发送。

凭据字段在发送前调用 `resolve_config_value()`：字段值是普通值时原样返回，是可调用对象时以零参数调用并使用返回值。`from_settings` 不复制配置字典，也不会捕获或延迟重试动态函数自身抛出的异常。

## Configuration matrix

| API | 参数 | 默认值 | 说明 |
| --- | --- | --- | --- |
| `Notify(channels=None, ...)` | `channels` | `None`（空元组） | 必须传 `BaseChannel` 实例列表，不是类。 |
| 同上 | `max_retries` / `retry_delay` / `retry_backoff` | `0` / `0.0` / `1.0` | `max_retries=2` 表示最多尝试 3 次。 |
| 同上 | `retriable_exceptions` | `(TimeoutError, ConnectionError, OSError)` | 供普通异常分类使用；HTTP 和 SMTP 有内置分类。 |
| `Notify(...)` / `RetryConfig` | 无效数字、负数或 bool | 立即校验失败 | `True`/`False` 不是合法 int/float，即使 Python 类型上 bool 是 int 子类。 |
| `configure_retry(...)` | 与 `Notify` 重试参数相同 | 返回同一实例 | 只影响后续发送；发送开始时先做状态快照。 |
| `from_settings(settings)` | `settings` | 必填字典 | key 匹配内置注册表；value 原样传给渠道构造器。 |
| `@notify` | `notify_on_success` / `notify_on_error` | `True` / `True` | 均必须是 bool，且不能同时为 False。 |
| `@notify` | `timeout` | `None` | 正数；只限制通知发送，不限制业务函数。 |
| `@notify` | `max_retries` / `retry_delay` / `retry_backoff` | `None`（继承实例配置） | 正整数/非负数字/正数；构造时校验。 |
| `@notify` | `retriable_exceptions` | `None`（继承实例配置） | 只接受异常类型 list/tuple。 |
| `MessageFormatter` | `success_template` / `error_template` | 内置中文模板 | 传非字符串抛 `NotifyConfigError`。 |

重试分类顺序：

| 异常 | 是否重试 |
| --- | --- |
| `httpx.HTTPStatusError` | 仅 408、429 或响应状态码 >= 500 |
| 其他 `httpx.RequestError` | 是 |
| `smtplib.SMTPAuthenticationError` | 否 |
| 其他 `smtplib.SMTPResponseException` | SMTP code 400-499 是，500+ 否 |
| 其他异常 | 只有类型在 `retriable_exceptions` 中才重试 |

## Common pitfalls

1. **装饰器必须带括号**：`@notify(...)` 正确；`@notify` 会把函数当成 `notify_instance` 并抛 `NotifyConfigError`。
2. **不要同时关闭成功和失败通知**：`notify_on_success=False, notify_on_error=False` 在装饰时抛 `NotifyConfigError`。
3. **不要给数字配置传 bool**：`timeout=True`、`max_retries=True`、`retry_delay=False`、`retry_backoff=True` 和 `Email({"port": True})` 都会被拒绝。
4. **空渠道不会失败**：`useNotify().publish("hello")` 正常返回，没有发送任何内容；部署前检查 `notify.channels`。
5. **直接发布与装饰器错误语义不同**：一个渠道失败时 `publish` 重抛该渠道异常；多个渠道失败时抛 `NotificationPublishError`，其 `.failures` 保留 `(channel_name, exception)`。装饰器内通知失败只记 warning。
6. **多渠道失败不会中断其他渠道**：同步按顺序逐个尝试，异步通过 `asyncio.gather` 并发执行；最后聚合失败。
7. **重试次数是额外次数**：`max_retries=2` 最多调用渠道 3 次。重试延迟按 `retry_backoff` 递增，同步用 `time.sleep`，异步用 `asyncio.sleep`。
8. **内置分类优先于自定义列表**：传入 `retriable_exceptions` 不能让 HTTP 500 变成不重试，也不能让 SMTP 认证失败变成重试；它只控制其他异常类型。
9. **发送开始后配置快照固定**：修改 `notify.channels` 或调用 `configure_retry` 不会影响已经开始的那次发送。
10. **`Email` 构造会验证 SMTP 账号，不验证收件人存在**：缺 `server`、`username`、`password`、`from_email`、`port` 或端口为 bool/越界会抛 `ValueError`；缺 `to_emails` 只在发送时记录错误并返回。
11. **HTTP 渠道的 token 校验时机不同**：Ntfy 构造时要求 `topic`；Bark、Ding、Feishu、WeChat、PushDeer 的 URL 在发送时才解析 token，构造阶段可能发现不了缺失。
12. **供应商业务失败在 HTTP 成功后才暴露**：例如钉钉返回 `errcode != 0` 或 PushOver 返回 `status != 1` 会抛 `ProviderResponseError`。
13. **动态凭据必须是零参数 callable**：发送前调用一次，库不传上下文参数，也不内置刷新、缓存或失败重放逻辑。
14. **异常消息会脱敏**：单渠道失败保留原异常类型但改写字符串参数；多渠道失败的 `NotificationPublishError` 消息也会脱敏常见 URL token/topic/key。
15. **默认实例按执行上下文隔离**：`set_default_notify_instance` 只影响当前 context；跨线程或任务时应在对应 worker 内设置并在结束后 `clear_default_notify_instance`。
16. **同步超时不取消后台请求**：业务函数立即返回，但已经开始的供应商请求可能继续运行并占用 4 个 worker 之一。

## Validation

仓库基线：

```bash
# shell：在仓库根目录执行
uv sync
uv run pytest -q
```

2026-12-11 在 tag `0.5.0` 上的预期结果是 `129 passed`。

隔离环境验证（不要复用仓库 `.venv`）：

```bash
# shell：安装当前仓库源码并检查公开 API
uv venv /tmp/use-notify-skill-venv --python 3.11
uv pip install --python /tmp/use-notify-skill-venv/bin/python .
/tmp/use-notify-skill-venv/bin/python check_public_api.py
```

如果要核对已发布版本，把安装命令替换为：

```bash
uv pip install --python /tmp/use-notify-skill-venv/bin/python "use-notify==0.5.0"
```

```python
# file: check_public_api.py
import use_notify
from use_notify import useNotifyChannel

REQUIRED = [
    "useNotify",
    "useNotifyChannel",
    "notify",
    "NotificationPublishError",
    "RetryConfig",
    "set_default_notify_instance",
    "get_default_notify_instance",
    "clear_default_notify_instance",
]
CHANNELS = [
    "Bark",
    "Chanify",
    "Console",
    "Ding",
    "Email",
    "Feishu",
    "Ntfy",
    "PushDeer",
    "PushOver",
    "WeChat",
    "WeCom",
    "BaseChannel",
]

missing = [name for name in REQUIRED if not hasattr(use_notify, name)]
missing += [name for name in CHANNELS if not hasattr(useNotifyChannel, name)]
assert not missing, f"missing: {missing}"
assert len(useNotifyChannel.CHANNEL_REGISTRY) == 11
print(f"public API OK: {len(REQUIRED)} names, {len(CHANNELS)} channel symbols")
```

预期输出：`public API OK: 8 names, 12 channel symbols`。

无外发行为验收：

- 构造 `Console()`、动态凭据配置和 `from_settings` 映射，只断言类型和 `len(notifications.channels)`。
- 注入自定义 `RecordingChannel`，分别执行同步发布、异步发布、装饰器成功和装饰器业务异常；断言捕获的标题/正文和业务异常继续传播。
- 重试验收使用会抛两次 `TimeoutError` 的测试替身和 `max_retries=2`；第三次成功，不访问网络。
- 对供应商格式化逻辑可调用 `build_request_payload(...)`；例如 `Ding({"token": "x"}).build_request_payload("body", title="title")` 应返回 `msgtype="markdown"`。

## Version & compatibility

- **基准**：`use-notify 0.5.0`（tag/branch commit `1ec9121`，2026-12-11）；包元数据要求 Python `>=3.11,<4.0`，MIT。
- **Python 边界**：0.5.0 只声明 3.11 和 3.12 classifiers；不要按旧教程假设 Python 3.8 可用。
- **依赖边界**：`httpx` 和 `usepy>=0.4.0` 都没有本仓库设定的上限；HTTP 行为可能随 httpx 大版本变化。对生产应用约束完整依赖版本。
- **0.x 稳定性**：项目仍是 0.x，minor 版本可能承载 breaking change；建议约束为 `use-notify>=0.5,<0.6`。
- **渠道外部 API**：本文件只覆盖当前实现；供应商文档变更、webhook 限流或 SMTP 策略不受本包版本控制。
- **仓库技能边界**：`skills/use-notify/SKILL.md` 只存在于仓库，不会进入 wheel；wheel 只包含 `use_notify` 包。根级 `SKILL.md` 是既有短入口，本文件是模板规范化后的完整版本。
