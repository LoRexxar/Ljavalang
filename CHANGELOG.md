# Changelog

All notable changes to Ljavalang are documented in this file.

## [v2.1.6] - 2026-12-06

### Fix 65: token positions after a Java 15+ text block

- 文本块（`"""` … `"""`）是跨多行的单个 token，但 `read_text_block` 只推进
  `i`/`j`，从不为 token 内部的换行更新 `current_line`/`start_of_line`
  （块注释读取器 `read_comment` 一直有这套记账），于是文件中其后所有
  token 的行号都提前「块内换行数」行。
- 真实形态（Apache Fineract 1.15.0 `SearchApiResource.java` /
  `SearchReadServiceImpl.java`，CVE-2026-64618 战役）：
  `advancedSearch` 109 → 84（三个 swagger 文本块，4 + 9 + 12 个块内换行）；
  sink `namedParameterJdbcTemplate.query` 249 → 187（六个 SQL 文本块）。
  检出行落在错误行号上，repro 期望与源码无法对拍。
- 修复：以 `"""` 开头的 String token 定位完成后，对 token 跨度做与
  `read_comment` 相同的行记账；token 自身仍报开头的 `"""` 所在行/列。
- 验证：tests/test_text_block_position.py 8 例（合成 + 忠实节选 + 冻结
  语料声明行对拍）；冻结语料新增 fineract__SearchApiResource.java /
  fineract__SearchReadServiceImpl.java（313 文件 100%）；A/B：已安装
  2.1.5 跑同文件 7 失败 / 源码树 javalang/test + tests 162 passed
  1 xfailed。

## [v2.1.5] - 2026-12-04

### Fix 64: `record` as a plain identifier inside method bodies

- `record` 是上下文关键字（JLS 3.8），在 record 声明之外是合法的
  变量/形参/字段/方法名。`parse_block_statement` 把所有首个
  非修饰符 token 为 `record` 的块语句无条件路由到
  `parse_class_or_interface_declaration → parse_record_declaration`，
  报 "Expected Identifier"，整文件 JavaSyntaxError。
  真实形态（GeoServer 2.25.5 `vfny/geoserver/global/Log4JFormatter.java:134-135`，
  CVE-2025-58360 战役）：`if (record.getMessage() == null) { record.setMessage("null"); }`
  → 1545 文件 sparse 树解析覆盖 1101/1102。
- 修复：仅 `record Identifier` 后接 `(`（或 `<` 类型参数再接 record 头）
  的形态进本地 record 声明分支；其余保留标识符语义，落到普通
  语句/局部变量路径。
- 验证：tests/test_record_identifier.py 6 例（GeoServer 形态、本地/泛型
  record 声明、`LogRecord record = ...`、孤立 `record.foo();`、类型级声明）；
  冻结语料门收 geoserver__Log4JFormatter.java（311 文件 100%）；A/B：
  撤修复 4 红（3 单测 + 语料门），修复后 javalang/test 141 passed
  1 xfailed + tests/ 13 passed；下游 Kunlun-M java normalizer 冒烟
  9 对照文件 2.1.4 vs 修复版 (node, edge) 全同，Log4JFormatter
  ERR→OK（377/454）。

## [v2.1.4] - 2026-11-21

### Fix 63: explicit-generic invocations keep their real member

- `parse_primary` 无条件用 qualified identifier 尾名覆写
  `identifier_suffix.member`，显式泛型见证调用
  `request.<String>getParameter("x")`（JLS 15.12）被改名为
  member='request'/qualifier=''，callee 名被销毁——下游所有名字匹配
  （source 注册表/sink 规则/CG 解析）全暗，实参却静默存活。
  OpenAM 16.1.0 oauth2 语料 117 处（CVE-2026-44203 战役发现）。
- 修复：仅 bare-name 后缀（member=None）取 pop 名；泛型后缀路径
  保留 `parse_explicit_generic_invocation_suffix` 已设置的 member。
  Selector 路径 `expr.<T>m()` 本就正确。
- 验证：新增 5 单测；全套 148 passed/1 xfailed；冻结语料门 309 文件
  100% 解析；AST 形状 A/B（venv 2.1.3 vs 修复树）冻结语料 0 文件变化。

（v2.1.1~v2.1.3 未留 changelog：v2.1.1 contextual keywords
'to'/'with'；v2.1.2 冻结语料门 309 文件 + Fix 61 语法缺口 + EOF
sentinel 修复；v2.1.3 spinnaker 战役 Fix 79a/b/c 上下文关键字扩展
requires/exports/opens/uses/provides/transitive/module + 参数化类型
方法引用 `List<String>::stream`，git 侧记录见 195d803。）

## [v2.0.2] - 2026-05-22

### 打包与发布

- 替换 `setup.py` + `MANIFEST.in` 为现代 `pyproject.toml`（PEP 621）
- 发布到 PyPI：`pip install ljavalang`
- 零外部依赖（移除 `six`）

### 移除 six 依赖

彻底移除 Python 2/3 兼容层 `six`，全部替换为 Python 3 原生写法：

- `parser.py`：`six.text_type()` → `str()`，`six.string_types` → `str`
- `tokenizer.py`：`six.text_type` → `str`，`six.unichr()` → `chr()`
- `ast.py`：`@six.add_metaclass(MetaNode)` → `class(metaclass=MetaNode)`

### 其他

- `docs/` 目录从 git 追踪中移除（本地保留，不同步到远程）
- setuptools 版本范围放宽至 `>=64.0,<70`

---

## [v2.0.1] - 2026-05-22

### 上游 Issue 全面修复（151 个 issue 分析）

分析 [c2nes/javalang/issues](https://github.com/c2nes/javalang/issues) 全部 151 个 issue，逐一分类处理。

**已修复的 Bug（6 项）**
- `#90`/`#117` — `DecimalInteger` 继承 `Integer` 而非跳级 `Literal`
- `#145` — char 字面量 `'a'` 生成 `Character` token 类型（非 `String`）
- `#81`/`#112` — 泛型内注解 `List<@NotNull String>` 解析支持（JSR 308 Type Annotations）
- `#141` — void 方法 `return_type` 返回 `'void'` 而非 `None`
- `#89`/`#142` — 链式方法调用丢失（核心修复）
- `#114`/`#41`/`#26` — prefix/postfix 一元运算符在括号子表达式中丢失

**已验证无需修复（26 项）**
- 在 Ljavalang 中均不重现，包括 `#76`/`#135`（`!` 运算符）、`#77`/`#150`（空语句）、`#19`（`__equals__` 自反性）、`#107`（转义差异 by design）等

**已实现的 Feature（5 项）**
- `#88` — Java 8 receiver parameter 支持（`Inner.this` 参数）
- `#133` — 新增 `javalang.visitor.JavaVisitor` 类（标准 visitor pattern）
- `#100` — `Position` namedtuple 添加 `range` 字段（`slice(start, stop)`）
- `#137` — `tokenize()` 添加 `return_index` 参数
- `#114`/`#41` — prefix/postfix operators 保留

**已拒绝（2 项）**
- `#51` — tokenization 错误忽略选项（掩盖错误不利调试）
- `#86` — Token 流还原代码（超出解析器职责）

### 上游 PR 合并（43 个 PR 分析）

分析 [c2nes/javalang/pulls](https://github.com/c2nes/javalang/pulls) 全部 43 个 PR，合并有价值的改动。

**从上游 PR 合并（3 项）**
- `PR #127` — tokenizer `read_integer_or_float` 中 `c_next=None` 防御性修复
- `PR #120` — `end_position` 属性：TryStatement、CatchClause、MethodDeclaration
- `PR #131` — `end_position` 属性：ClassDeclaration、ConstructorDeclaration、InterfaceDeclaration

**确认 Ljavalang 已独立实现（5 项）**
- `PR #114` / `PR #117` / `PR #100` / `PR #133` / `PR #137`

**确认无需合并（9 项）**
- `PR #92`（破坏性太大）、`PR #97`（566 行需独立规划）、`PR #104`（已根本解决）等

### 测试
- 新增 39 个上游 issue/PR 回归测试（27 bug + 12 feature）
- 全部 112 个测试通过，0 回归

---

## [v2.0.0] - 2026-05-22

### Java 9-22 语法支持

从上游 javalang 仅支持 Java 8，扩展到完整支持 Java 9 至 Java 22 的所有主要语法特性。

**Java 9**
- TWR effectively final 变量（`try (x) { ... }`）
- `module-info.java`（module / open module / requires / exports / opens / uses / provides）
- 接口 private 方法
- 匿名类 diamond 操作符

**Java 10-11**
- `var` 局部变量类型推断
- `var` 在 for-each / try-with-resources / lambda 参数中

**Java 14**
- Switch expression（`case X ->` 箭头语法 + 多标签 + `yield` 语句）
- Switch expression 表达式级（`return switch(...)` / `int y = switch(...)`）
- Pattern matching `instanceof`（`obj instanceof String s`）

**Java 15**
- Text block（`"""..."""` 三引号字符串）

**Java 16**
- `record` 类声明
- 局部 record / enum（方法体内定义）
- record 作为类成员声明

**Java 17**
- `sealed` class / interface + `permits` 子句
- `non-sealed` 修饰符

**Java 21**
- Pattern matching switch（`case String s ->`）
- Record pattern 解构（`case Point(int x, int y) ->`）
- 嵌套 record pattern
- `case null` 匹配

**Java 22**
- Unnamed variable `_`
- Unnamed lambda 参数

### 核心架构修复

- **链式调用 bug 修复**：`a.b().c()` 不再被错误地放入 `selectors` 扁平列表，而是正确嵌套为 `MethodInvocation` 限定符链。这是 Ljavalang 的核心改进，解决了静态分析工具（Kunlun-M）中大量 sink 漏报问题。

### 测试与 CI

- 73 个测试用例，覆盖 Java 8-22 全版本语法
- GitHub Actions CI：Python 3.9 / 3.10 / 3.11 / 3.12 矩阵，每次 commit/PR 自动运行
- 全版本回归测试 36/36 通过（100%）

---

## [v1.0.0] — 基于上游 javalang

上游 c2nes/javalang 最后版本，支持 Java 8 语法。
