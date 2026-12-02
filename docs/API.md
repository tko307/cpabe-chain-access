# REST API 说明

服务启动后，交互式文档位于 `http://localhost:PORT/docs`。

## 通用约定

- 请求体为 `application/json`。
- 策略属性使用 `and`、`or`、`threshold(k, attr1, attr2, ...)`。
- 属性名建议使用 `department:dispatch`、`role:operator` 这类带命名空间的字符串。
- 链完整性异常时，解密接口直接拒绝返回明文。

## 健康检查

`GET /api/health`

响应示例：

```json
{
  "status": "ok",
  "app": "CP-ABE Dispatch Data Sharing",
  "version": "1.0.0",
  "cpabe_backend": "compat",
  "chain_blocks": 2,
  "chain_valid": true
}
```

## 属性列表

`GET /api/attributes`

## 策略校验

`POST /api/policy/validate`

```json
{
  "policy": "threshold(2, \"role:operator\", \"role:auditor\", \"clearance:level3\")",
  "attributes": ["role:operator", "clearance:level3"]
}
```

返回：

```json
{
  "valid": true,
  "policy": "threshold(2, \"role:operator\", \"role:auditor\", \"clearance:level3\")",
  "attributes_in_policy": ["role:operator", "role:auditor", "clearance:level3"],
  "satisfied": true,
  "normalized_policy": "threshold(2, \"role:operator\", \"role:auditor\", \"clearance:level3\")"
}
```

## 签发属性密钥

`POST /api/users/{user_id}/keys`

```json
{
  "attributes": ["department:dispatch", "role:operator", "clearance:level3"]
}
```

## 加密并上链

`POST /api/encrypt`

```json
{
  "data": "华东调度中心 2026-12-01 10:00 主变有功 128.4 MW",
  "policy": "(\"department:dispatch\" and \"role:operator\" and \"clearance:level3\") or \"role:auditor\"",
  "metadata": {
    "source": "SCADA",
    "data_class": "dispatch"
  }
}
```

返回 `record_id`、`chain_index`、`chain_hash` 和 `created_at`。明文不会写入链上。

## 解密

`POST /api/decrypt`

```json
{
  "record_id": "上面返回的记录 ID",
  "user_id": "operator-east"
}
```

属性不足时返回：

```json
{
  "success": false,
  "record_id": "abc",
  "user_id": "operator-east",
  "reason": "user attributes do not satisfy the access policy",
  "chain_verified": true
}
```

## 记录与链校验

- `GET /api/records`
- `GET /api/records/{record_id}`
- `GET /api/chain/verify`

## 攻击测试

`POST /api/attacks/simulate`

```json
{
  "attack_type": "all"
}
```

`attack_type` 可选 `all`、`policy_bypass`、`attribute_forgery`、`chain_tamper`。

返回结果中的 `success` 表示攻击是否成功。课程要求攻击应被阻止，因此正常结果中三类攻击的 `success` 均为 `false`。

## 错误码

| HTTP 状态 | 含义 |
| --- | --- |
| 200 | 成功 |
| 400 | 策略语法、JSON 或参数错误 |
| 404 | 记录不存在 |
| 403 | 属性策略不满足或链完整性异常 |

