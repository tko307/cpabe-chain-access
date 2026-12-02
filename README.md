# 调度数据链上共享与 CP-ABE 访问控制

要求：Windows 10/11、PowerShell、WSL2、Ubuntu-22.04。详细安装见 [docs/INSTALL_WSL.md](docs/INSTALL_WSL.md)。

```powershell
wsl --install -d Ubuntu-22.04
wsl -d Ubuntu-22.04
```

在 WSL 内进入项目目录：

```bash
cd /mnt/d/download/workspace/cpabe-chain-access

## 一键部署脚本

chmod +x scripts/install_and_run.sh
APP_PORT=1738 ./scripts/install_and_run.sh

##启动命令
.venv/bin/python -m uvicorn app.main:app --host 0.0.0.0 --port 1738

服务地址：`http://localhost:APP_PORT`，接口文档：`http://localhost:APP_PORT/docs`。


## 核心能力

- CP-ABE 兼容策略引擎：支持 `and`、`or`、`threshold(k, ...)`。
- 数据加密：属性密钥封装 + AES-256-GCM 数据加密。
- 链上锚定：密文摘要写入追加式哈希链，篡改可发现。
- REST API：密钥签发、加密、解密、记录查询、链校验。
- Web 页面：属性签发、策略校验、加密/解密、攻击测试。
- 攻击验证：策略绕过、属性伪造、链篡改三类测试。

## 目录

```text
app/                 FastAPI 应用、策略解析、加密引擎、链服务、静态页面
tests/               单元测试与端到端测试
docs/                安装、运行、设计、报告与台账文档
scripts/             Ubuntu 一键运行和 Charm-Crypto 安装脚本
data/                运行期密文、用户密钥和链数据，不入库
keys/                运行期属性密钥，不入库
```

## 测试与覆盖率

```bash
python -m pytest -q
python -m pytest --cov=app --cov-report=term-missing
```

当前测试：`17 passed`。

## 两种加密后端

默认 `CPABE_BACKEND=compat`，不依赖原生密码库，适合本地、CI 和教师盲测。安装 Charm-Crypto 后，可设置 `CPABE_BACKEND=charm` 使用 BSW07 CP-ABE 配对方案：

```bash
sudo bash scripts/install_charm_ubuntu.sh
CPABE_BACKEND=charm APP_PORT=1738 bash scripts/install_and_run.sh
```


