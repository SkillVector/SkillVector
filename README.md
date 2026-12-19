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
