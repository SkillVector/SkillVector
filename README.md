# SkillVector · 智向

AI 专业学生职业发展导航与模拟面试平台。此仓库负责统管项目资料、品牌资源和前后端子仓库；应用代码与提交历史分别维护在两个独立仓库中。

## 仓库结构

| 路径 | 内容 | 仓库 |
| --- | --- | --- |
| [`web/`](./web) | React + TypeScript 前端 | [SkillVector/web](https://github.com/SkillVector/web) |
| [`server/`](./server) | Rust 后端 | [SkillVector/server](https://github.com/SkillVector/server) |
| [`icon.svg`](./icon.svg) / [`icon.png`](./icon.png) | 应用图标源文件与 PNG | 本仓库 |
| [`AI赋能职业发展和面试指导产品.docx`](./AI赋能职业发展和面试指导产品.docx) | 课程设计要求 | 本仓库 |

## 克隆

```bash
git clone --recurse-submodules git@github.com:SkillVector/SkillVector.git
```

若已克隆总控仓库：

```bash
git submodule update --init --recursive
```

## 更新前后端

先进入对应子目录，按普通 Git 仓库提交并推送代码：

```bash
cd web # 或 cd server
git add .
git commit -m "your change"
git push
```

之后回到总控仓库，提交更新后的子模块引用：

```bash
cd ..
git add web # 或 git add server
git commit -m "Update web submodule"
git push
```

总控仓库记录子模块的具体提交版本；前后端代码仍分别推送至各自仓库。

## 后端运维与数据库配置
[systemd 服务](./deploy/skillvector.service) 以 `skillvector` 用户运行 `/opt/skillvector/current/skillvector-server`。默认 SQLite 数据库与签名密钥保存在 `/var/lib/skillvector`。配置项见[生产环境示例](./deploy/production.env.example)。通过控制台配置 SMTP 或数据库可热重载，进程和管理密钥保持不变。手动修改 `/etc/skillvector/production.env` 后仍需执行 `systemctl restart skillvector`，重启会轮换管理密钥。
首次升级热重载功能时，部署新版后端并重启一次，以 root 身份运行 `install -m 0755 deploy/skillvector /usr/local/bin/skillvector` 更新控制台入口。保持管理监听启用，`ADMIN_RUNTIME_DIR` 使用 `/var/lib/skillvector/admin-run`。控制台通过该目录下的 Unix 套接字向运行中的服务提交变更。
在服务器上运行 `skillvector`，或通过 `ssh -t root@<服务器地址> skillvector` 连接控制台。输入 `status` 查看服务和数据库状态，`stats` 查看汇总数据，`logs` 查看实时请求（回车或 Ctrl+C 返回）。`exit`、Ctrl+D 或断开 SSH 仅关闭客户端。停服使用 `systemctl stop skillvector`。

在私有终端运行 `skillvector smtp set` 设置发信邮箱。密码栏可粘贴单行授权码，输入以星号显示。按 `Ctrl+U` 清空重填，按回车进入确认。用户名和密码须同时填写或同时留空。输入 `y` 后检查 SMTP 连接及所配置的认证，不发送测试邮件。`skillvector smtp clear` 可关闭发信。

在私有终端运行 `skillvector db set`，按提示选择[数据库类型](./server/README.md#数据库配置)，输入 URL 和用户名、密码或令牌。`skillvector db reset` 切回默认 SQLite。服务会连接目标库、执行表结构迁移并检查就绪状态。切换不复制或删除原库数据，已开始的请求仍可能写入原库。会话以目标库为准，用户可能需要重新登录。

检查通过后，控制台更新 `/etc/skillvector/production.env`（明文，权限 `0600`）并通知服务切换。检查失败保留原配置，不回滚目标库已执行的迁移。若提示保存后未收到确认，请检查服务并重新应用配置。`skillvector db status` 和 `skillvector smtp status` 显示文件中的配置状态。
