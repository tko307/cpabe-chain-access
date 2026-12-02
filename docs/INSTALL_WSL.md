# WSL2 + Ubuntu-22.04 安装与一键部署

## 1. 环境基线

课程要求：

- Windows 平台
- 通过 PowerShell 安装 WSL2
- 发行版使用 Ubuntu-22.04
- Python
- B/S 模式
- 端口使用学号后四位 `1738`

建议 Windows 10 版本 2004 及以上，或 Windows 11。安装前先打开“启用或关闭 Windows 功能”，确认“适用于 Linux 的 Windows 子系统”和“虚拟机平台”已启用。

## 2. 安装 WSL2

以管理员身份打开 PowerShell：

```powershell
wsl --install -d Ubuntu-22.04
```

如果已有 WSL 但版本不是 2：

```powershell
wsl --set-default-version 2
wsl --set-version Ubuntu-22.04 2
```

重启电脑后，Ubuntu 首次启动会要求创建普通用户名和密码。创建完成后执行：

```bash
sudo apt update
sudo apt upgrade -y
```

## 3. 取得项目文件

在 Windows 中把项目目录放到任意位置，例如 `D:\download\workspace\cpabe-chain-access`。在 WSL 内进入：

```bash
cd /mnt/d/download/workspace/cpabe-chain-access
```

如果文件在 `/mnt/c` 下也可以，但建议复制到 Linux 文件系统，避免跨文件系统 IO 变慢：

```bash
cp -r /mnt/d/download/workspace/cpabe-chain-access ~/cpabe-chain-access
cd ~/cpabe-chain-access
```

## 4. 一键运行

```bash
chmod +x scripts/install_and_run.sh
APP_PORT=1738 CPABE_BACKEND=compat ./scripts/install_and_run.sh
```

其中 `1738` 是本项目固定端口。脚本会：

1. 检查 Python 3；
2. 创建虚拟环境 `.venv`；
3. 安装 `requirements.txt`；
4. 启动 `uvicorn`。

看到以下输出即启动成功：

```text
Uvicorn running on http://0.0.0.0:1738
```

在 Windows 浏览器访问 `http://localhost:1738`。

## 5. Docker Compose 部署

WSL2 内安装 Docker Engine，或使用 Docker Desktop 开启 WSL Integration。

```bash
cp .env.example .env
# 已固定 APP_PORT=1738
docker compose up --build -d
docker compose ps
```

常用命令：

```bash
docker compose logs -f
docker compose down
docker compose restart
```

容器把 `./data` 和 `./keys` 挂载到宿主机，密文、链数据和运行期密钥会持久化。

## 6. 安装 Charm-Crypto（可选）

默认 `compat` 后端不需要原生库。若答辩要求演示完整 CP-ABE BSW07 配对方案，在 WSL 内执行：

```bash
sudo bash scripts/install_charm_ubuntu.sh
CPABE_BACKEND=charm APP_PORT=1738 ./scripts/install_and_run.sh
```

Charm-Crypto 需要 `libgmp`、`libpbc`、`libssl` 和 Python 头文件。安装脚本已经包含这些依赖。若网络不能访问 GitHub，可提前把 Charm 源码放入 `/opt/charm`，脚本检测到目录后不会重复克隆。

## 7. 排错

### WSL 未识别

```powershell
dism.exe /online /enable-feature /featurename:Microsoft-Windows-Subsystem-Linux /all /norestart
dism.exe /online /enable-feature /featurename:VirtualMachinePlatform /all /norestart
```

### 端口被占用

```bash
ss -lntp | grep 1738
```

如果被占用，先关闭占用 `1738` 端口的进程，并检查 `.env`。

### 跨文件系统运行慢

把项目复制到 `~/cpabe-chain-access`，不要直接在 `/mnt/d` 运行。

### 页面打不开

确认服务监听 `0.0.0.0`，并检查 Windows 防火墙是否允许 `1738` 端口。

