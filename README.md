# Return Window Desk

[English](README.md) | 中文

## Hero Section

Return Window Desk 是一个本地优先的退货/保修截止日期工作台，帮助用户管理可能需要退货、退款或保修的购买记录。

- 导入订单 CSV、粘贴收据文本，或手动补录购买记录。
- 根据可编辑的商家政策规则计算退货和保修截止日期。
- 在窗口关闭前生成优先级队列和证据清单。

上线前补充截图或 GIF。

快速体验：

```bash
python server.py
```

打开 `http://127.0.0.1:8788`，点击 **Load sample**，再点击 **Run analysis**。

## 问题

用户经常知道某个商品可能要退，但真正麻烦的是一串琐碎动作：找订单确认邮件、查商家政策、计算最后退货日、找收据、拍照片、判断哪个商品最紧急。等到想起来处理时，退货窗口可能已经关闭。

## 为什么现有方式不够

邮件搜索能找到收据，但不会计算截止日期。表格可以记录，但需要用户手动填每个购买记录和政策。商家账户只能看到单个平台的订单。日历提醒有用，但前提是用户已经知道正确日期。

Return Window Desk 补的是中间这一段：把购买证据变成截止日期和行动清单。

## 这个项目做什么

`订单 CSV / 粘贴收据文本 / 手动购买记录 -> 标准化购买记录复核 -> 退货/保修截止日期分析 -> 行动优先级队列 -> Markdown/JSON 报告`

## 核心功能

- 灵活 CSV 字段映射，支持 `purchase_date`、`date`、`merchant`、`store`、`item`、`product`、`amount`、`order_id` 等常见字段。
- 粘贴收据或订单文本解析，适合从邮件或 PDF 复制出来的内容。
- 手动补录单个购买记录。
- 可编辑商家政策 JSON，用于退货和保修窗口。
- 退货截止日期、保修截止日期、政策方式、复核标记和优先级评分。
- 每个行动项都有证据清单。
- Markdown 和 JSON 导出。

## 为什么有用

它把分散的购买记录变成退货窗口行动板：哪些商品还能退、哪些保修快到期、哪些缺少收据、联系商家前需要准备什么证据。

## 演示

上线前补充截图或 GIF。

样例包含 20 多条购买记录，覆盖 Amazon、Best Buy、Apple、Target、Walmart、Costco 和 IKEA，包括临近截止、窗口已关闭、缺少收据、瑕疵商品、错发商品、已开封风险和高价值保修问题。

## 快速开始

```bash
cd products/product-021/repo
python server.py
```

然后打开：

```text
http://127.0.0.1:8788
```

不需要联网，不需要登录邮箱/商家账户，不需要 API key。

## 输入 / 输出示例

示例 CSV：

```csv
purchase_date,merchant,item,order_id,amount,status
2026-04-20,Best Buy,USB-C Monitor,BBY-2201,329.99,return
2026-04-18,Amazon,Running Shoes,AMZ-8821,89.95,wrong_item
```

输出文件：

```text
outputs/return-window-report.md
outputs/return-window-report.json
```

示例输出：

```text
Best Buy - USB-C Monitor: start_return_now
Return deadline: 2026-05-05
Evidence: receipt, item photos, merchant policy, payment proof
```

## 使用场景

- 在退货窗口关闭前检查近期购买。
- 为瑕疵商品或错发商品准备证据。
- 跟踪高价值电子产品或家电的保修截止日期。
- 联系商家前检查是否缺少收据。
- 跨多个商家比较退货紧急程度。

## 工作原理

分析器会把不同 CSV 字段映射成统一购买记录模型，用保守规则解析粘贴的收据文本，再应用商家政策规则，计算退货和保修截止日期。优先级评分会考虑截止日期距离、商品金额、缺失证据和用户标记的状态，最后导出 Markdown 和 JSON 报告。

## 项目结构

```text
return_window_desk/analyzer.py  解析、政策规则、截止日期分析和导出
server.py                       本地 HTTP 服务
web/                            浏览器界面
samples/                        真实感购买记录样例
examples/                       粘贴收据文本样例
tests/                          单元测试
scripts/smoke_test.py           用户视角 smoke test
```

## 路线图

- Amazon、Shopify、Apple、Best Buy、Target、Walmart、PayPal 的 source-specific preset。
- PDF/邮件附件文本提取辅助功能。
- UI 内可编辑政策表。
- 退货和保修截止日期日历导出。
- 本地加密购买历史。

## 限制

Return Window Desk 不连接邮箱、商家账户、银行或物流系统。它不会自动提交退货或保修申请。商家政策会因商品、会员、地区、第三方卖家和商品状态而变化，所以截止日期是需要用户核验的估算。当前不实现 PDF/图片 OCR；用户可以粘贴已经提取出的收据文本。

## 许可证

MIT

## Language

English version: [README.md](README.md)

