# 心动伴侣

一个用 Python Flask 构建的中文 AI 恋爱模拟伴侣网页。支持多用户注册登录、SQLite 保存聊天记录和伴侣设定，并通过 OpenAI 兼容的 Chat Completions 接口调用模型。

## 运行

```powershell
python -m pip install -r requirements.txt
Copy-Item .env.example .env
python app.py
```

打开浏览器访问：

```text
http://127.0.0.1:5000
```

## 模型配置

在 `.env` 中配置兼容 OpenAI 的接口：

```text
SECRET_KEY=change-me-in-production
AI_BASE_URL=https://api.openai.com/v1
AI_API_KEY=你的密钥
AI_MODEL=gpt-4o-mini
```

如果没有配置 `AI_API_KEY`，网页仍然可以注册、登录、保存设定和写入用户消息；发送聊天时会提示先配置模型接口。

## 功能

- 多用户注册、登录、退出
- 密码哈希保存
- 每个用户独立的伴侣设定
- 每个用户独立的聊天记录
- 恋爱模拟风格系统提示词
- OpenAI 兼容接口调用失败时友好提示
