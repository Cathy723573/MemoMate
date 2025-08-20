**策划案《信息管理助手 ——记己人/MemoMate》**
## **一、产品概述**
### **1.1 产品名称**
**信息管理助手 ——记己人/MemoMate**
### **1.2 产品定位**
构建一个**嵌入式AI信息助手**，帮助用户在协作工具中**高效收集、分类、管理和分享碎片化信息**，提升团队内部的信息同步效率和任务追踪能力。
### **1.3 目标用户**
- **个人用户**：需要记录灵感、待办事项、链接、图片等内容的员工。
- **团队成员**：希望在协作平台上统一管理各类信息、便于分享与同步的知识型工作者。
- **管理员/项目负责人**：负责权限设置、用户协作管理的高阶用户。
### **1.4 产品形态**
- **左侧侧边栏**：**嵌入式侧边栏小助手**（类似“微信”中的“文件传输助手”），显示最新消息或提示。
- **右侧窗口**：点击后弹出一个**与助手交互的聊天框界面**，支持输入、搜索、查看历史记录。支持**跨生态调用内容**（如文档、邮件、会议笔记等）
- **顶部合适位置新增看板按钮**：直接跳转至多维信息看板页面，按类型组织数据。


## **二、核心功能模块**
#### **2.1 左侧侧边栏（对话框）——“记己人”**
- 功能定位：入口 + 最近消息展示
- 展示内容：
  - 用户最近上传的信息摘要（
  - 例如：“今日收到5条待办；1个链接；一组图片”）
  - 类似于这种：

![图片描述](images/dialogboxes.png)


#### **2.2 右侧对话界面 – 用户交互窗口**
##### **功能描述：**
- 点击左侧助手图标后，右侧弹出一个**实时交互窗口**，用户可以在这里与助手进行对话。
##### **A. 输入功能：**
- **支持多种形式输入**：
  - 文本（密码、待办、灵感等）
  - 图片、文档上传
##### **B. 搜索功能：**
- 支持关键词搜索，能跨看板检索用户存储的信息。
- 结果可按时间、类型、关键词进行筛选。
- 每条结果展示预览内容、来源看板、时间戳等。
##### **C. 历史记录查看：**
- 支持上滑唤出历史记录面板。
- 每条记录可点击进入该内容的详细看板视图（如文档、图片、链接等）。
### **2.3 新增“看板”按钮 – 跳转到信息管理界面**
#### **功能描述：**
- 在右侧面板顶部或侧边添加一个\*\*“看板”按钮\*\*，点击后可跳转至独立的**信息管理界面**。
- 看板页面由多个分类组成的卡片式布局，每个看板展示相应类型的信息。


## **三、看板系统（信息管理主界面）**
### **3.1 智能分类与标签推荐**
- 当用户在对话界面中输入内容时，系统会自动**识别内容类型**（文本、文档、图片等）。
- 自动分配默认分类，并**推荐用户自定义标签**（如“项目A”、“市场分析”等）。
- 用户可以选择确认标签或调整分类；若未选择，则自动归类到“默认卡板”。


### **3.2 看板类型及功能详解**

|**看板类型**|**功能点**|
| :- | :- |
|**日历**|基于时间轴展示所有待办事项、会议提醒、事件日期 可切换年、月、日视图 支持拖动/添加事件|
|**待办事项**|显示待办事项列表  支持打勾标记已完成 支持按时间排序、按关键子筛选、按期限过滤（如“今天”、“明天”）|
|**灵感市集**|灵感、想法、备注等非结构化信息展示 支持按日期、关键词筛选|
|**链接收集**|收集的外部链接整理展示 支持标签分类、关键词搜索 可一键打开链接|
|**相册**|类似相册浏览 支持缩略图查看、按标签筛选、支持点赞/评论|
|**文件收集**|展示最新5个文件名 支持按类型（Word/PDF/图片等）筛选 支持关键字和时间筛选|
|**保密区**|收藏密码信息，在点击后需要输入密码才能查看|


### **3.3 分享与权限管理功能**
- **权限管理**：
  - 邀请好友加入看板
  - 设置权限：仅查看、可编辑、可下载
  - 管理已邀请人员，支持移除或修改权限
- **合作方式**：
  - 在看板内可以直接@成员
  - 支持评论、批注、版本控制
  - 数据同步更新实时推送
- **分享功能**：
  - 分享方式可通过看板下增加"邀请好友"tab，用户可以选择分享所有看板或某一个看板。


## **四、用户体验设计（UX）**
### **4.1 核心用户旅程**
1. **用户在协作平台中看到助手图标**（左侧侧边栏）；
1. **点击助手图标 → 弹出对话界面**；
1. **在对话界面中输入信息、搜索内容，或者查看历史记录**；
1. **点击“看板”按钮 → 跳转Z至信息管理界面**；
1. **在看板界面中浏览、管理、分享信息内容**；
1. **多人协作时，其他成员也可访问看板内容，根据权限进行互动**。
### **4.2 交互细节建议**
- **自然语言输入**：无需结构化输入，如“我的邮箱是 <xxx@xxx.com>，请存入密码看板”。
- **智能推荐标签**：系统自动提示可用标签，减少用户操作成本。
- **可视化分类界面**：采用卡片式布局，增强信息可读性与管理效率。
- **实时反馈机制**：每次操作后有明确提示（如“已保存到待办看板”）。
- **无障碍设计**：支持键盘导航、屏幕阅读器适配。
### **4.3 边界条件**
- **无网络时的离线模式切换规则:**用户在无网络情况下，智能对话助手仍能保存本地数据，待网络恢复后同步更新。

## **五、技术实现**

### **5.1 技术栈**
```markdown
前端：HTML + Tailwind + Js
后端：Flask + Template，数据使用 SQLite 保存
```

### **5.2 配置要求**
```markdown
## 你需要在服务端提供配置 KEY 的位置，允许用户设置Key、模型名。
默认文本模型：qwen-plus

## 默认接入平台提供方（阿里云百炼），你需要再次咨询用户，确认是只接入阿里云百炼或者 OpenRouter
```

### **5.3 通义千问（阿里云百炼）**

#### **5.3.1 通义千问模型列表**
```bash
curl --location 'https://dashscope.aliyuncs.com/compatible-mode/v1/models' \
--header 'Authorization: Bearer <YOUR-DASHSCOPE-API-KEY>' \
--header 'Content-Type: application/json'
```

#### **5.3.2 通义千问（非流式）**
```bash
curl -X POST https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions \
-H "Authorization: Bearer $DASHSCOPE_API_KEY" \
-H "Content-Type: application/json" \
-d '{
    "model": "qwen-plus",
    "messages": [
        {
            "role": "system",
            "content": "You are a helpful assistant."
        },
        {
            "role": "user", 
            "content": "你是谁？"
        }
    ]
}'
```

#### **5.3.3 通义千问（流式）**
```bash
curl --location "https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions" \
--header "Authorization: Bearer $DASHSCOPE_API_KEY" \
--header "Content-Type: application/json" \
--data '{
    "model": "qwen-plus",
    "messages": [
        {
            "role": "system",
            "content": "You are a helpful assistant."
        },
        {
            "role": "user", 
            "content": "你是谁？"
        }
    ],
    "stream":true
}'
```

#### **5.3.4 通义千问流式返回格式**
```json
data: {"choices":[{"delta":{"content":"","role":"assistant"},"index":0,"logprobs":null,"finish_reason":null}],"object":"chat.completion.chunk","usage":null,"created":1726132850,"system_fingerprint":null,"model":"qwen-max","id":"chatcmpl-428b414f"}
data: {"choices":[{"finish_reason":null,"delta":{"content":"我是"},"index":0,"logprobs":null}],"object":"chat.completion.chunk","usage":null,"created":1726132850,"system_fingerprint":null,"model":"qwen-max","id":"chatcmpl-428b414f"}
data: {"choices":[{"delta":{"content":"来自"},"finish_reason":null,"index":0,"logprobs":null}],"object":"chat.completion.chunk","usage":null,"created":1726132850,"system_fingerprint":null,"model":"qwen-max","id":"chatcmpl-428b414f"}
…
data: {"choices":[],"object":"chat.completion.chunk","usage":{"prompt_tokens":22,"completion_tokens":17,"total_tokens":39},"created":1726132850,"system_fingerprint":null,"model":"qwen-max","id":"chatcmpl-428b414f"}
data: [DONE]
```

### **5.4 通义万象 2.2**

#### **5.4.1 获取 ID**
```bash
curl -X POST https://dashscope.aliyuncs.com/api/v1/services/aigc/text2image/image-synthesis \
    -H 'X-DashScope-Async: enable' \
    -H "Authorization: Bearer $DASHSCOPE_API_KEY" \
    -H 'Content-Type: application/json' \
    -d '{
    "model": "wan2.2-t2i-flash",
    "input": {
        "prompt": "一间有着精致窗户的花店，漂亮的木质门，摆放着花朵"
    },
    "parameters": {
        "size": "1024*1024",
        "n": 1
    }
}'
```

#### **5.4.2 成功响应**
```json
{
    "output": {
        "task_status": "PENDING",
        "task_id": "0385dc79-5ff8-4d82-bcb6-xxxxxx"
    },
    "request_id": "4909100c-7b5a-9f92-bfe5-xxxxxx"
}
```

#### **5.4.3 获取结果**
```bash
curl -X GET \
--header "Authorization: Bearer $DASHSCOPE_API_KEY" \
https://dashscope.aliyuncs.com/api/v1/tasks/86ecf553-d340-4e21-xxxxxxxxx
```


#### **5.4.4 响应示例**

**成功响应：**
```json
{
    "request_id": "f767d108-7d50-908b-a6d9-xxxxxx",
    "output": {
        "task_id": "d492bffd-10b5-4169-b639-xxxxxx",
        "task_status": "SUCCEEDED",
        "submit_time": "2025-01-08 16:03:59.840",
        "scheduled_time": "2025-01-08 16:03:59.863",
        "end_time": "2025-01-08 16:04:10.660",
        "results": [
            {
                "orig_prompt": "一间有着精致窗户的花店，漂亮的木质门，摆放着花朵",
                "actual_prompt": "一间有着精致雕花窗户的花店，漂亮的深色木质门上挂着铜制把手。店内摆放着各式各样的鲜花，包括玫瑰、百合和向日葵，色彩鲜艳，生机勃勃。背景是温馨的室内场景，透过窗户可以看到街道。高清写实摄影，中景构图。",
                "url": "https://dashscope-result-wlcb.oss-cn-wulanchabu.aliyuncs.com/1.png"
            }
        ],
        "task_metrics": {
            "TOTAL": 1,
            "SUCCEEDED": 1,
            "FAILED": 0
        }
    },
    "usage": {
        "image_count": 1
    }
}
```

**失败响应：**
```json
{
    "request_id": "e5d70b02-ebd3-98ce-9fe8-759d7d7b107d",
    "output": {
        "task_id": "86ecf553-d340-4e21-af6e-xxxxxx",
        "task_status": "FAILED",
        "code": "InvalidParameter",
        "message": "xxxxxx",
        "task_metrics": {
            "TOTAL": 4,
            "SUCCEEDED": 0,
            "FAILED": 4
        }
    }
}
```

### **5.5 OpenRouter（各类模型）**

#### **5.5.1 获取模型列表**
```bash
curl https://openrouter.ai/api/v1/models
```

#### **5.5.2 返回示例**
```json
{
  "data": [
    {
      "id": "string",
      "name": "string",
      "created": 1741818122,
      "description": "string",
      "architecture": {
        "input_modalities": [
          "text",
          "image"
        ],
        "output_modalities": [
          "text"
        ],
        "tokenizer": "GPT",
        "instruct_type": "string"
      },
      "top_provider": {
        "is_moderated": true,
        "context_length": 128000,
        "max_completion_tokens": 16384
      },
      "pricing": {
        "prompt": "0.0000007",
        "completion": "0.0000007",
        "image": "0",
        "request": "0",
        "web_search": "0",
        "internal_reasoning": "0",
        "input_cache_read": "0",
        "input_cache_write": "0"
      },
      "canonical_slug": "string",
      "context_length": 128000,
      "hugging_face_id": "string",
      "per_request_limits": {},
      "supported_parameters": [
        "string"
      ]
    }
  ]
}
```

#### **5.5.3 对话接口**
```bash
curl https://openrouter.ai/api/v1/chat/completions \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer $OPENROUTER_API_KEY" \
  -d '{
  "model": "openai/gpt-4o",
  "messages": [
    {
      "role": "user",
      "content": "What is the meaning of life?"
    }
  ]
}'
```

#### **5.5.4 返回（非流式）**
```json
{
  "id": "gen-12345",
  "choices": [
    {
      "message": {
        "role": "assistant",
        "content": "The meaning of life is a complex and subjective question...",
        "refusal": ""
      },
      "logprobs": {},
      "finish_reason": "stop",
      "index": 0
    }
  ],
  "provider": "OpenAI",
  "model": "openai/gpt-3.5-turbo",
  "object": "chat.completion",
  "created": 1735317796,
  "system_fingerprint": {},
  "usage": {
    "prompt_tokens": 14,
    "completion_tokens": 163,
    "total_tokens": 177
  }
}
```

#### **5.5.5 流式返回**
```json
: OPENROUTER PROCESSING
data: {"id":"gen-1754191709","provider":"Alibaba","model":"qwen/qwen3","object":"chat.completion.chunk","created":1754191709,"choices":[{"index":0,"delta":{"role":"assistant","content":""},"finish_reason":null,"native_finish_reason":null,"logprobs":null}],"system_fingerprint":null}
data: {"id":"gen-1754191709","provider":"Alibaba","model":"qwen/qwen3","object":"chat.completion.chunk","created":1754191709,"choices":[{"index":0,"delta":{"role":"assistant","content":"你好"},"finish_reason":null,"native_finish_reason":null,"logprobs":null}],"system_fingerprint":null}
data: {"id":"gen-1754191709","provider":"Alibaba","model":"qwen/qwen3","object":"chat.completion.chunk","created":1754191709,"choices":[{"index":0,"delta":{"role":"assistant","content":"！"},"finish_reason":null,"native_finish_reason":null,"logprobs":null}],"system_fingerprint":null}
data: {"id":"gen-1754191709","provider":"Alibaba","model":"qwen/qwen3","object":"chat.completion.chunk","created":1754191709,"choices":[{"index":0,"delta":{"role":"assistant","content":""},"finish_reason":"stop","native_finish_reason":"stop","logprobs":null}],"system_fingerprint":null}
data: {"id":"gen-1754191709","provider":"Alibaba","model":"qwen/qwen3","object":"chat.completion.chunk","created":1754191709,"choices":[{"index":0,"delta":{"role":"assistant","content":""},"finish_reason":null,"native_finish_reason":null,"logprobs":null}],"usage":{"prompt_tokens":14,"completion_tokens":2,"total_tokens":16}}
data: [DONE]
```
## **六、用户鉴权**

### **6.1 概述**
```markdown
我需要增加鉴权能力
```

### **6.2 用户管理**
```markdown
- 用户可以注册新账户
- 用户可以登录和退出
- 用户可以修改密码
- 用户可以查看个人信息
```

### **6.3 管理员功能**
```markdown
- 管理员有单独的用户管理界面
- 管理员可以查看所有用户列表
- 管理员可以重置任意用户的密码
- 管理员可以禁用或启用用户账户
- 管理员可以修改用户角色权限
- 管理员可以编辑用户的个人信息
```

### **6.4 权限控制**
```markdown
- 区分普通用户和管理员角色
- 某些页面和功能需要登录后才能访问
- 管理员可以访问额外的管理功能
- 未登录用户自动跳转到登录页面
```

### **6.5 安全要求**
```markdown
- 密码需要加盐后安全存储
- 登录状态要能持久保存
- 防止未授权访问
- 同一个IP多次登录失败后，拉黑该IP 24 小时
- 被拉黑的IP在24小时内无法进行任何登录尝试
```

### **6.6 用户体验**
```markdown
- 登录后记住用户状态，刷新页面不需要重新登录
- 提供友好的错误提示信息
- 支持自动登录功能
- 管理员界面要清晰易用
- IP被拉黑时给出明确的提示信息
```

### **6.7 技术栈**
```markdown
密码要保存到本地，可以使用 SQLite
```
