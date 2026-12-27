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
[systemd 服务](./deploy/skillvector.service) 以 `skillvector` 用户运行 `/opt/skillvector/current/skillvector-server`。默认 SQLite 数据库与签名密钥保存在 `/var/lib/skillvector`。配置项见[生产环境示例](./deploy/production.env.example)。修改 `/etc/skillvector/production.env` 后执行 `systemctl restart skillvector`。重启会轮换管理密钥。
以 root 身份运行 `install -m 0755 deploy/skillvector /usr/local/bin/skillvector` 安装或更新控制台入口。
在服务器上运行 `skillvector`，或通过 `ssh -t root@<服务器地址> skillvector` 连接控制台。输入 `status` 查看服务和数据库状态，`stats` 查看汇总数据，`logs` 查看实时请求（回车或 Ctrl+C 返回）。`exit`、Ctrl+D 或断开 SSH 仅关闭客户端。停服使用 `systemctl stop skillvector`。

在私有终端运行 `skillvector smtp set` 设置发信邮箱。密码栏可粘贴单行授权码，输入以星号显示。按 `Ctrl+U` 清空重填，按回车进入确认，输入 `y` 才会保存并重启服务。密码留空会清除原密码。

在私有终端运行 `skillvector db set`，按提示选择[数据库类型](./server/README.md#数据库配置)，输入 URL 和用户名、密码或令牌。确认后会替换 `/etc/skillvector/production.env` 中的数据库配置（明文，权限 `0600`），重启服务并检查就绪状态。启动失败会恢复原配置，不回滚数据库内容。`skillvector db status` 仅显示配置类型，`skillvector db reset` 切回默认 SQLite。切换不会复制或删除已有数据。部署控制台中也可输入 `db set`、`db status` 或 `db reset`。
