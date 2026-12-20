# 智向 · Rust 后端规划

## 1. 目标与范围

后端服务为智向提供账号、岗位需求、技能档案、简历、模拟面试和教师人才推荐能力。采用 Rust 实现，SQLite 保存课程作业规模的结构化数据；模型调用和实时音视频凭据统一由服务端管理。

课程要求中的注册、企业岗位信息录入、AI 岗位技能分析、学生技能自评、AI 简历生成与编辑、音视频模拟面试、教师按岗位推荐学生及批量简历下载列为首期范围。产品附录里的自动招聘爬取、标准化题库测评、能力画像、成长路径、标杆人物库、班级学情和学校报告属于可选扩展，不阻塞首期交付。

## 2. 建议技术栈与分层

- **Rust stable + Axum + Tokio**：HTTP API、异步运行时和 SSE 流式响应。
- **SQLx + SQLite**：编译期可检查的查询、迁移脚本和异步数据库访问；SQLx 查询宏需要在构建环境提供与迁移一致的 schema，或采用运行时查询并在 CI 单独校验。
- **Serde**：请求、响应和配置序列化。
- **Argon2id**：密码哈希；禁止保存明文密码。
- **JWT 或随机 opaque token**：认证。课程项目优先使用短期 access token；若采用 refresh token，数据库只存其哈希并支持撤销。
- **Tracing**：结构化日志、请求关联 ID 和错误追踪；日志不记录密码、令牌、简历全文或模型密钥。
- **Typst**：服务端将简历数据排版为 PDF，限制 A4 约 1 至 1.5 页。

建议按业务边界组织模块，先维持单体服务，不拆微服务：

```text
src/
  app.rs                 # 路由、共享状态、中间件装配
  config.rs              # 环境变量与启动校验
  error.rs               # 统一错误码与 HTTP 映射
  auth/                  # 注册、登录、身份提取、角色授权
  users/                 # 用户资料与角色
  jobs/                  # 岗位录入、检索、AI 技能解析
  skills/                # 技能字典、学生技能自评、项目经历
  resumes/               # 简历 CRUD、AI 草稿、PDF 导出
  interviews/            # 面试会话、轮次、反馈和实时会话凭据
  recommendations/       # 教师端候选人匹配、定制简历、批量导出
  assistant/             # 跨页面共享的 AI 助手会话
  ai/                    # 模型接口抽象、提示词、配额和供应商适配器
  db/                    # SQLite pool、迁移、事务
  storage/               # 导出文件临时存储与清理
migrations/
```

HTTP handler 只负责校验输入、调用业务服务并映射响应；权限判断、事务和领域规则放在业务层。AI 服务统一从 `ai` 模块调用，不能由各 handler 自行拼接供应商 URL 或读取密钥。

## 3. API 约定

- 前缀：`/api/v1`；JSON 使用 `snake_case` 字段，时间统一为 UTC RFC 3339。
- 成功响应直接返回资源或分页对象；错误统一为 `{ "error": { "code": "...", "message": "...", "request_id": "..." } }`。不向客户端返回 SQL、供应商原始错误或堆栈。
- 列表接口使用 `limit`、`cursor`（或小数据量下的 `page`、`page_size`）；限制单页最大值。创建/变更接口校验所有者和角色。
- `/api/v1` 的登录与邮件激活允许匿名访问，其他业务路由统一要求 `Authorization: Bearer <access_token>`，按服务端账号角色和资源归属授权；不开放自助注册。超级管理员在独立的内网监听端口通过 `/admin` 管理全部账号、配置前端登录地址，并向教职工、招聘者或学生发送激活邮件；管理令牌与业务令牌不互通。教职工也可创建学生及招聘者账号。下表包含规划接口，已实现范围见 [后端说明](../server/README.md)。
- 下表中的 `{id}` 为 UUID 字符串；错误响应、认证中间件和健康检查不逐项重复列出。

### 3.1 健康与认证

| 方法 | 路由 | 访问 | 用途 |
| --- | --- | --- | --- |
| `GET` | `/health/live` | 公开 | 进程存活探针，不访问外部 AI 服务 |
| `GET` | `/health/ready` | 公开/内网 | 检查 SQLite 可用性，供部署探针使用 |
| `POST` | `/auth/login` | 公开 | 已开户账号邮箱密码登录；首次须设置新密码才发令牌 |
| `POST` | `/auth/refresh` | 已登录/refresh token | 可选；轮换 refresh token 并撤销旧 token |
| `POST` | `/auth/logout` | 已登录 | 撤销当前业务会话 |
| `GET` | `/me` | 已登录 | 获取当前账号资料和角色 |
| `PATCH` | `/me` | 已登录 | 修改姓名、年级、专业、毕业状态、意向岗位等资料 |
| `GET` | `/teacher/students` | 教师 | 查询本人导入的学生 |
| `POST` | `/teacher/students/import` | 教师 | 批量创建学生账号，初始密码仅当次返回 |
| `PATCH` | `/teacher/students/{id}` | 所属教师 | 停用或启用学生账号，停用时撤销其业务会话 |
| `POST` | `/teacher/recruiters` | 教师 | 创建并分发招聘者账号及一次性初始密码 |

### 3.2 岗位需求与技能

| 方法 | 路由 | 访问 | 用途 |
| --- | --- | --- | --- |
| `GET` | `/jobs` | 已登录 | 师生分页浏览全部岗位；招聘者仅查看本人发布的岗位 |
| `POST` | `/jobs` | 招聘者 | 发布企业招聘信息，由服务端记录创建者 |
| `GET` | `/jobs/{job_id}` | 已登录 | 查看岗位详情及最近一次 AI 技能分析 |
| `PATCH` | `/jobs/{job_id}` | 创建者/教师 | 编辑岗位描述和结构化信息 |
| `DELETE` | `/jobs/{job_id}` | 创建者/教师 | 软删除或归档岗位，保留引用该岗位的历史面试和推荐数据 |
| `POST` | `/jobs/{job_id}/analyses` | 已登录 | 请求 AI 从企业信息与岗位描述提取技能、经验和职责要求；保存带版本的分析结果 |
| `GET` | `/jobs/{job_id}/analyses/{analysis_id}` | 已登录 | 查询分析状态和结构化结果 |
| `GET` | `/skills` | 已登录 | 浏览统一技能字典，供技能自评和岗位需求引用 |
| `GET` | `/me/skills` | 已登录 | 查看本人技能评价 |
| `PUT` | `/me/skills/{skill_id}` | 已登录 | 创建或更新自评等级、证据说明和最近使用时间 |
| `DELETE` | `/me/skills/{skill_id}` | 已登录 | 删除本人一条技能自评 |
| `GET` | `/me/projects` | 已登录 | 查看本人项目经历 |
| `POST` | `/me/projects` | 已登录 | 新增项目经历、职责、成果和使用技术 |
| `PATCH` | `/me/projects/{project_id}` | 所有者 | 编辑项目经历 |
| `DELETE` | `/me/projects/{project_id}` | 所有者 | 删除项目经历 |

岗位分析应返回可保存的 JSON 结构，例如技能名称、重要度、必需/加分属性和原文依据。AI 输出先按 schema 校验；无法解析时返回可重试的业务错误，不把未经校验的文本写入关系字段。

### 3.3 简历

| 方法 | 路由 | 访问 | 用途 |
| --- | --- | --- | --- |
| `GET` | `/me/resumes` | 已登录 | 列出本人简历 |
| `POST` | `/me/resumes` | 已登录 | 创建简历，支持从个人资料、技能和项目经历初始化 |
| `GET` | `/me/resumes/{resume_id}` | 所有者 | 查看简历结构化内容和版本 |
| `PATCH` | `/me/resumes/{resume_id}` | 所有者 | 保存用户编辑后的简历内容，采用乐观并发版本号避免覆盖 |
| `DELETE` | `/me/resumes/{resume_id}` | 所有者 | 删除本人简历 |
| `POST` | `/me/resumes/{resume_id}/drafts` | 所有者 | AI 根据本人经历生成或改写简历草稿；草稿不覆盖用户已确认版本 |
| `POST` | `/me/resumes/{resume_id}/exports` | 所有者 | 生成 A4 PDF，返回短时下载地址或流式文件响应 |
| `GET` | `/me/resumes/{resume_id}/exports/{export_id}` | 所有者 | 查询导出状态或下载已生成文件 |

简历内容按结构化 JSON 存储（教育、技能、项目、实习、摘要等），保留 `version` 和更新时间。导出时检查页数和内容长度；生成文件使用随机文件名，短期保存并定期清理，不将简历正文或 PDF URL 设为公开资源。

### 3.4 模拟面试和共享 AI 助手

| 方法 | 路由 | 访问 | 用途 |
| --- | --- | --- | --- |
| `POST` | `/interviews` | 已登录 | 创建模拟面试；指定简历、岗位、面试轮次和 `text`/`audio`/`video` 模式 |
| `GET` | `/interviews` | 已登录 | 列出本人面试 |
| `GET` | `/interviews/{interview_id}` | 所有者 | 查看状态、轮次和面试反馈 |
| `POST` | `/interviews/{interview_id}/rounds` | 所有者 | 开始一面、二面等新轮次并生成针对性问题 |
| `POST` | `/interviews/{interview_id}/messages` | 所有者 | 提交文字回答，获取下一问题或结束反馈 |
| `POST` | `/interviews/{interview_id}/realtime-session` | 所有者 | 获取短期、限时、绑定单次面试的音视频供应商临时凭据及连接参数 |
| `POST` | `/interviews/{interview_id}/complete` | 所有者 | 完成面试并生成专业能力、表达和改进建议反馈 |
| `GET` | `/interviews/{interview_id}/transcript` | 所有者 | 查看文字记录和反馈；录音/录像默认不持久化 |
| `DELETE` | `/interviews/{interview_id}` | 所有者 | 删除会话及关联记录 |
| `GET` | `/assistant/conversations` | 师生 | 列出本人的助手会话 |
| `POST` | `/assistant/conversations` | 师生 | 创建本人的助手会话 |
| `GET` | `/assistant/conversations/{conversation_id}/messages` | 所有者 | 获取对话记录 |
| `POST` | `/assistant/conversations/{conversation_id}/messages` | 所有者 | 发送消息；支持 SSE 流式回答，可传 `context_ref` 引用授权范围内的业务数据 |
| `DELETE` | `/assistant/conversations/{conversation_id}` | 所有者 | 删除会话及消息 |

实时音视频优先采用浏览器 WebRTC 与供应商媒体服务直连，由后端仅签发短时临时凭据和必要的 ICE/连接信息，避免 Rust 服务转发高带宽媒体流。若所选供应商不支持临时凭据，应由后端中转媒体信令且不向客户端暴露长期密钥。面试开始前明确告知是否录音；默认只保存用户同意保留的文字记录。临时凭据绑定用户、面试 ID、模式和短有效期，并限制一次使用或并发会话数。

### 3.5 教师端人才推荐

| 方法 | 路由 | 访问 | 用途 |
| --- | --- | --- | --- |
| `POST` | `/teacher/recommendations` | 教师 | 根据岗位、技能权重和可选筛选条件计算候选学生及匹配理由 |
| `GET` | `/teacher/recommendations/{recommendation_id}` | 教师 | 查看推荐结果和所用岗位/技能分析版本 |
| `GET` | `/teacher/students` | 教师 | 按授权范围检索学生资料、技能和项目摘要；避免默认暴露不相关个人数据 |
| `POST` | `/teacher/recommendations/{recommendation_id}/resume-exports` | 教师 | 为选定学生生成面向岗位的定制简历并打包下载 |

匹配结果应保存计算时使用的岗位分析版本、评分权重和候选快照，便于解释和复现。教师批量下载限制单次人数和文件大小；每份简历只使用学生已授权、且岗位推荐所需的资料。首期匹配可用技能覆盖率、技能重要度加权分和项目证据规则实现；需要语义向量时再增加 embedding，不强制依赖向量数据库。

## 4. SQLite 数据设计

建议以 UUID 文本主键、UTC ISO 8601 文本时间戳、外键和迁移脚本管理数据。核心表：

| 表 | 关键字段与关系 |
| --- | --- |
| `users` | `id`、唯一 `email`、`password_hash`、`role`（student/teacher/recruiter，旧数据保留 alumni）、`display_name`、`student_no`、`teacher_id`、`must_change_password`、`activation_hash`、`activation_expires_at`、`email_verified_at`、`major`、`grade`、`graduation_year`、`created_at`、`updated_at`、`disabled_at` |
| `login_settings` | 单条记录，`frontend_url` 为激活后登录地址 |
| `sessions` | `token_hash`、`user_id`、`expires_at`；存储有效业务会话 |
| `refresh_tokens`（可选） | `id`、`user_id`、`token_hash`、`expires_at`、`revoked_at`；仅 refresh-token 模式使用 |
| `jobs` | `id`、`created_by`、`company_name`、`title`、`description`、`location`、`contact`、`created_at` |
| `job_analyses` | `id`、`job_id`、`model`、`prompt_version`、`status`、`result_json`、`error_code`、`created_at`；保留历史版本 |
| `skills` | `id`、唯一 `name`、`category`、`description` |
| `job_skill_requirements` | `job_analysis_id`、`skill_id` 或未映射技能名、`importance`、`is_required`、`evidence`；组合唯一约束 |
| `user_skills` | `user_id`、`skill_id`、`level`、`evidence`、`updated_at`；`(user_id, skill_id)` 唯一 |
| `projects` | `id`、`user_id`、`name`、`description`、`role`、`outcome`、`started_at`、`ended_at` |
| `resumes` | `id`、`user_id`、`title`、`content_json`、`version`、`created_at`、`updated_at` |
| `resume_exports` | `id`、`resume_id`、`requested_by`、`status`、`storage_key`、`expires_at`、`created_at` |
| `interviews` | `id`、`user_id`、`resume_id`、可空 `job_id`、`mode`、`status`、`consent_recorded_at`、时间戳 |
| `interview_rounds` | `id`、`interview_id`、`round_number`、`focus`、`feedback_json`、`started_at`、`completed_at` |
| `interview_messages` | `id`、`round_id`、`role`、`content`、`created_at`；不保存音视频二进制 |
| `assistant_conversations` | `id`、`user_id`、`context_type`、可空 `context_id`、`created_at`、`updated_at` |
| `assistant_messages` | `id`、`conversation_id`、`role`、`content`、`created_at`、可选 `usage_json` |
| `recommendations` | `id`、`teacher_id`、`job_id`、`job_analysis_id`、`criteria_json`、`created_at` |
| `recommendation_candidates` | `recommendation_id`、`student_id`、`score`、`reason_json`、`resume_export_id`；组合唯一约束 |
| `ai_usage` | `id`、`user_id`、`feature`、`model`、`input_tokens`、`output_tokens`、`request_id`、`created_at`；用于配额和成本核对 |

外键启用 `ON DELETE` 规则：账户删除时清除个人资料和对话；岗位、技能字典等被历史数据引用时归档而非硬删。为用户邮箱、外键、岗位状态/创建时间、对话时间及配额日期建立索引。迁移中设置 `PRAGMA foreign_keys = ON`；连接初始化配置 busy timeout，启用 WAL，并限制 SQLite pool 写并发，避免多个写事务互相争用。该规模无需 Redis、PostgreSQL 或向量数据库。

SQLite 文件和导出目录都属于敏感数据：部署时限制文件权限、纳入加密备份并验证恢复流程；不要把数据库文件放在可被静态 Web 服务器下载的目录。课程演示单机部署即可，备份使用 SQLite 在线备份 API 或一致性快照，不能在写入期间直接复制主数据库文件而忽略 WAL。

## 5. AI 接口与防止被当作反向代理滥用

### 5.1 信任边界

```text
浏览器 / App  ──用户 access token──>  Rust API  ──服务端密钥──>  AI 供应商
                    │                    │
             用户与角色授权       配额、限流、输入输出校验
```

模型供应商的长期 API key 只存在服务端环境变量或部署密钥管理器中；永不写入前端 bundle、SQLite、日志、错误响应或仓库。服务端 AI adapter 固定允许的供应商和模型清单，不接受客户端提交任意 `base_url`、模型 endpoint、任意系统提示词或任意供应商凭据，避免形成开放代理或 SSRF 入口。

**公网客户端无法通过一个嵌入前端的共享密钥证明自己是官方客户端。** 攻击者能复制请求并经自己的反向代理转发；CORS、`Origin`、`Referer`、混淆代码和前端 API key 只能减少普通误用，不能阻止有意代理。防护目标应是让每次调用都绑定真实用户身份并受服务端配额约束，而不是承诺彻底阻止请求被转发。

### 5.2 首期必须实施

1. **强制用户认证和逐资源授权。** AI 路由必须要求有效 token；业务数据只能引用当前用户有权访问的简历、岗位和会话。教师功能另做角色授权。禁止匿名模型调用。
2. **服务端限流与额度。** 按用户 ID、IP 和功能设置分钟级速率、并发请求数、日请求数/ token 数上限；对登录单独限流，账号创建权限由内网管理接口和教职工路由限制。SQLite `ai_usage` 持久化每日用量，在事务中检查并占用额度；启动时限制并发 AI 请求数。额度耗尽返回 `429` 和 `Retry-After`。
3. **限制请求规模和成本。** 限制 JSON body 大小、消息长度、上下文轮数、上传文件大小、生成 token 上限、请求超时和并发数。客户端只能选择产品允许的功能参数，不能自行设定高价模型、无限 token 或采样参数范围。
4. **供应商密钥隔离。** 密钥由部署注入，不进入源码或前端；开发、演示、生产使用不同密钥，配置最小权限和供应商侧消费告警/硬限额，支持快速轮换。日志和 tracing 对授权头、密钥和个人内容脱敏。
5. **流式响应受控。** SSE 连接要求认证；设置最大流时长、空闲超时、并发上限和客户端断连取消上游请求。不要让断开的连接继续消耗模型费用。
6. **跨域与传输安全。** 生产仅允许明确的前端 Origin，启用 HTTPS；对 cookie 认证模式使用 CSRF 防护和 SameSite 设置。CORS 只是浏览器边界，不替代认证、授权或限流。
7. **异常检测和审计。** 记录 user ID、功能、模型、用量、结果状态、request ID 和时间，不记录密钥或默认记录提示词全文。对短时大量账号、同 IP 扫描、重复失败和异常用量触发更严格限流或暂时冻结。

### 5.3 反代与实时会话的补充措施

- 管理端口默认仅监听回环地址，可通过空 `ADMIN_BIND_ADDRESS` 关闭；启动时生成只保留在内存中的 64 字符随机管理密钥，本机同账号 CLI 可查看或在线重置，不允许配置固定密钥。公网代理不得转发管理端口；跨主机访问须经受限内网 HTTPS 入口。匿名访客不调用有成本的 AI 功能。
- 限制允许的 `Host` 和反向代理转发头来源；部署网关只信任已知代理写入的 `X-Forwarded-For`，不直接信任客户端伪造的转发头。应用和网关都执行请求体、超时和速率限制。
- 可对高成本操作增加短时、单次使用、绑定用户和用途的服务端签发 nonce；这能降低重放，但不能替代用户认证，持有有效用户会话的人仍可能转发请求。
- WebRTC 临时凭据必须短时有效、仅能访问特定面试房间并限制发布/订阅权限；禁止发放可调用通用 AI 或管理供应商资源的长期凭据。
- Origin 校验、设备指纹或验证码可作为异常流量的附加门槛，不作为唯一授权手段。不要宣称可以完全防止反向代理；公开服务只能通过身份、配额、成本上限和监控控制滥用影响。

### 5.4 统一 AI 调用流程

1. 校验 access token、角色、资源所有权、请求大小和功能额度。
2. 从服务端业务数据构造受控上下文；用户输入作为不可信数据，不可覆盖系统策略或访问其他用户记录。
3. 选择服务端配置的模型与提示模板版本，设置 token 上限和超时。
4. 校验供应商响应结构和最大长度；对结构化输出反序列化并检查 schema 后才落库。
5. 记录用量、结果状态和 request ID；SSE 中途失败发送统一错误事件并关闭连接，不返回密钥、原始供应商响应或内部堆栈。

## 6. 通用安全与隐私要求

- 使用 Argon2id 哈希密码；登录错误不区分“账号不存在”和“密码错误”。所有写操作检查资源所有者，拒绝越权访问。
- SQLite 查询使用参数绑定；动态排序字段只能从服务端白名单选择。密码、token、简历和面试记录不写普通访问日志。
- 用户数据按最少必要原则收集。提供账户停用/删除流程，并明确简历、对话、面试记录的保留期限；操作结果和第三方 AI 数据处理方式需在界面告知用户。
- 上传文件首期尽量只接受结构化文本；若支持 PDF/DOCX，限制文件类型、大小和解析资源，随机化存储名，禁止直接执行或公开访问上传内容。
- 所有服务端错误使用稳定错误码；AI 供应商不可用时返回明确的可重试错误，不把“空答案”伪装成成功。

## 7. 实施顺序与课程项目交付

1. **基础服务：** Axum 启动、配置、SQLite 迁移、统一错误和日志、健康检查、登录、运维创建教职工、教职工开户学生与招聘者，以及角色授权。
2. **学生核心数据：** 用户资料、岗位录入/浏览、技能字典与自评、项目经历。
3. **AI 与简历：** 岗位技能解析、简历生成/编辑、Typst PDF 导出、AI 用量和限流。
4. **模拟面试：** 多轮问答、反馈、WebRTC 供应商临时凭据和文字记录；按实际音视频供应商接入能力实现。
5. **教师推荐：** 候选人技能匹配、解释理由、定制简历和批量 PDF 下载。
6. **可选扩展：** 招聘数据自动采集、题库测评与能力画像、成长路径、标杆案例、教师学情分析和学校报告，按课程时间与真实数据来源决定是否实施。

首期验收应覆盖：教职工账号可由超级管理员创建；已开户学生、招聘者和教职工可以登录且权限正确；招聘者可提交企业岗位需求；岗位分析结果能转为结构化技能要求；学生技能和项目可进入可编辑简历并导出 A4 PDF；面试至少支持真实的音频或视频交互并能生成反馈；教师能按岗位筛选候选人并批量导出已授权简历；AI 调用具备服务端密钥隔离、认证、限流、额度、超时和用量记录。
