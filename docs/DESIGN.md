# 系统设计说明

## 1. 题目分析

实现“调度数据链上共享的属性加密与访问控制”。核心问题有三个：

1. 调度数据通常包含主变有功、母线电压、遥控操作等敏感业务数据，不能明文共享。
2. 不同岗位访问范围不同，传统“按人授权”难以适应复杂岗位组合。
3. 数据共享后需要证明密文未被替换，因此密文摘要应写入可审计的链式账本。

系统采用“CP-ABE 策略加密 + 链上锚定 + Web 管理界面”的产品形态。

## 2. 总体架构

```text
Browser
   |
   | HTTPS/HTTP
   v
FastAPI REST API
   |-----------------------------|
   v                             v
CPABE Backend                 Hash Chain
   |                             |
   | policy -> key share         | block -> hash
   v                             v
AES-256-GCM Data Encryption    Ciphertext Metadata
   |
   v
CipherStore + JSON Files
```

组件说明：

| 组件 | 职责 |
| --- | --- |
| Web UI | 属性签发、加密、解密、策略校验、攻击测试 |
| FastAPI | REST API、参数校验、统一错误处理 |
| Policy Engine | 策略词法/语法解析、AST 构建、策略判定 |
| CPABE Backend | 属性密钥管理、策略秘密共享、数据密钥恢复 |
| Hash Chain | 密文摘要锚定、哈希链完整性校验 |
| CipherStore | 密文包持久化 |

## 3. CP-ABE 方案

### 3.1 生产后端

生产/密码学答辩模式使用 Charm-Crypto 的 `CPabe_BSW07`。BSW07 是 Bethencourt-Sahai-Waters 密文策略属性基加密方案，基于双线性配对。

主要步骤：

1. `setup()` 生成主公钥和主私钥。
2. `keygen(pk, mk, attributes)` 为用户属性集合生成私钥。
3. `encrypt(pk, message, policy)` 使用策略加密消息。
4. `decrypt(pk, sk, ciphertext)` 仅在属性满足策略时恢复消息。

代码通过 `HybridABEnc` 使用 CP-ABE 加密随机会话密钥，再使用对称加密保护实际数据。

### 3.2 兼容后端

为保证无原生密码库环境可一键运行，默认后端 `compat` 实现同构接口：

- 策略树支持 `and`、`or`、`threshold`。
- 属性密钥使用 RSA-2048 属性公私钥。
- 数据使用 AES-256-GCM。
- 数据密钥通过线性秘密共享分发到策略叶子节点。

兼容后端的策略语义：

| 节点 | 加密时 | 解密时 |
| --- | --- | --- |
| AND | Shamir `n-of-n` 共享 | 收集全部子秘密并插值恢复 |
| OR | 同一秘密分发给每个子节点 | 任一子节点成功即可 |
| threshold | Shamir `k-of-n` 共享 | 至少收集 k 个子秘密 |

该实现不依赖双线性配对，适合本地测试和教师盲测，同时保留与 Charm 后端一致的调用接口。

## 4. 策略语法

支持三类表达式：

```text
("department:dispatch" and "role:operator")
("role:auditor" or "role:operator")
threshold(2, "role:operator", "role:auditor", "clearance:level3")
```

策略解析后生成 AST，API 同时返回规范化策略和策略涉及的属性集合。

## 5. 链上锚定

密文包生成后，系统计算：

```text
cipher_hash = SHA-256(canonical_json(cipher_package))
```

区块结构：

```json
{
  "index": 2,
  "timestamp": 1733018400.0,
  "payload": {
    "record_id": "...",
    "policy": "...",
    "attributes": ["..."],
    "cipher_hash": "...",
    "metadata": {}
  },
  "previous_hash": "...",
  "nonce": 0,
  "payload_hash": "...",
  "hash": "..."
}
```

链采用轻量工作量证明，默认难度为 2。校验时逐块检查前驱哈希、载荷哈希和区块哈希。

## 6. 攻击测试

### 6.1 策略绕过

用户 `operator-east` 拥有 `dispatch`、`operator`、`level2`、`east`，但策略要求 `level3`。系统拒绝返回明文。

### 6.2 属性伪造

用户实际只签发了 `department:dispatch`，却声称拥有 `role:auditor`。后端根据签发记录拒绝伪造属性。

### 6.3 链篡改

攻击测试修改链中最后一个区块的载荷但不重新挖矿。链校验发现 `payload_hash` 或区块哈希不匹配。

课程量化指标“绕过攻击成功率 ≤5%”在本设计中为 0%，因为属性策略不满足时不会进入数据密钥恢复阶段。

## 7. 性能基准建议

运行 `pytest --cov=app` 得到测试结果后，记录以下数据：

| 指标 | 测量方法 | 建议结果 |
| --- | --- | --- |
| 加密时延 | API 加密接口计时 | compat 后端通常小于 200 ms |
| 解密时延 | API 解密接口计时 | 小于 200 ms |
| 链写时延 | 难度 2 时记录 | 通常小于 100 ms |
| 内存占用 | `docker stats` | 小于 120 MB |
| 测试覆盖率 | `pytest --cov` | 目标大于 60% |

答辩前应在 WSL2 内实际测量并填入自己的结果。

## 8. 技术取舍

| 取舍 | 选择 | 理由 |
| --- | --- | --- |
| 原生 CP-ABE 库 | Charm-Crypto | 标准 BSW07 方案，学术认可 |
| 默认后端 | compat | 教师盲测无需编译 GMP/PBC，部署稳定 |
| 数据加密 | AES-256-GCM | 同时提供机密性和完整性 |
| 链实现 | 轻量哈希链 | 无需外部节点，可一键演示 |
| Web 框架 | FastAPI | Python 同栈，自动生成接口文档 |
| 持久化 | JSON 文件 | 课程规模下足够，避免数据库依赖 |

## 9. 局限与改进

当前实现局限：

1. compat 后端不是双线性配对 CP-ABE，只能作为兼容实现；密码学答辩应使用 Charm 后端。
2. 属性密钥由服务端托管，生产环境应迁移到用户侧安全模块或硬件密钥。
3. 链没有分布式共识，只证明本地数据未被篡改。
4. 默认 HTTP，生产应加 TLS 和身份认证。
5. RSA 属性密钥生成成本较高，属性数量很多时应改用 ECC 或分层密钥。

后续可增加属性撤销、代理重加密、链上智能合约访问控制和基于角色的密钥轮换。

