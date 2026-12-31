# DOI 驱动的论文复核流程 v1

保留原仓库、贡献记录及已有证据。不以教师身份、学校或问题数量打分。分析单位是 DOI 和具体论文版本；不建立个人黑名单。

## 1. 来源与题录

先以 Crossref DOI 元数据核对论文身份及出版后更新。Retraction Watch 的 CSV 或 REST 信息可复用，官方说明：
https://www.crossref.org/documentation/retrieve-metadata/retraction-watch/
原始 DOI、更新 DOI、类型和日期分开保存；原始出版者声明决定具体措辞，撤稿不能自动称为造假。更新数据可能缺漏；未检索到不代表没有更正。
OpenAlex 用于发现作者和作品，不能把同名、旧机构或合著关系当成身份核验。已通过图谱核实的关系才绑定 person_id；其余留待关联。
检查开放许可和站点条款；不转载全文、原始私人数据、联系人或未经授权材料。

## 2. 自动筛查与独立复核

- 数值：单位、范围、总和、百分比、四舍五入、分母、统计口径。
- 方法：样本与分组、随机化、重复实验定义、缺失值、统计检验适用条件、数据划分。不得从方法不清楚推定造假。
- 可重复性：数据/代码存档链接、版本、运行条件、引用与许可，不自动执行未知作者代码。
- 图表：仅在合法取得原始图并能定位面板、版本、坐标和条件后比较；相似性仅作线索。
- 同一记录必须有原始来源、页码/表图、复算或最小复现、可替代解释和反证。一项检查可得到无异常结果。
- 不能复核的候选、个人怀疑和关联线索仅留本地，不放公开 PR 的正文或文件。

## 3. 输出与合并

每篇 DOI 独立文件 `reviews/<稳定标识>.md`，文件内容必须包括规范 DOI。区分已排除疑点、可复核观察、官方记录、待核查（后者不公开），记录验证状态、日期和版本。一个 DOI 只维护一份记录及其变更历史；更新另一个贡献者记录时，先与负责人协调。保持原文裁定和解释，不添加无证据的定性。论文题录、自动检查报告和证据复核结果分层。
每12小时批量汇总 PR，只有经过独立复核并无私人信息的客观观察或官方事实可合并；不要把未核查论文列表放在 PR 描述。报告检查总数、已排除、待核数量（仅计数）、核实结果数与耗时，而不是“查到多少造假”。主维护者检查准确 head，独立打开原文，并统一生成索引。

## 4. 本地试点工具

`python scripts/crossref_lookup.py 10.1038/s41467-023-37888-w`
查询 Crossref 公共 API 并输出最小化题录与 update-to/update-policy 相关字段。不会访问论文全文，不会下载个人联系方式，不进行自动裁定或发布。网络限制或失败直接报告；无更新字段仅表示该次返回没有更新。后续批处理按来源速率限制和条款扩展。

### 从原论文反查更正通知

`python scripts/crossref_lookup.py --screen 10.1038/s41467-023-37888-w`

原 DOI 元数据与 Crossref [updates 反向筛选](https://www.crossref.org/documentation/retrieve-metadata/rest-api/rest-api-filters/) 分开查询。仅保留候选通知明确指向原 DOI 的 update-to 关系，规范化去重；标题含 Correction 不足为证。返回超过单页、网络失败或无候选时，分别记录不完整或此次未检出，均不作无更正的保证。须独立核对出版社原始通知。支持最多50个 DOI 顺序查询，默认每个 DOI 间隔一秒；429或网络失败按未完成处理、不绕过限制。

### 提交前静态门槛

`python scripts/review_gate.py reviews/*.md`

新投稿使用单独的 DOI 和证据层级字段（Markdown 行内代码写法见 README）（或官方记录、已排除疑点）。脚本检查 DOI 重复、公开状态、常见电子邮箱格式、HTTPS 来源和必要的复核栏目。输入文件仅作为文本读取，不执行其中的程序，不输出命中的联系方式。未通过时先改正，不能上传待核查草稿；门槛通过不代表来源真实、结论正确、身份已核实或没有敏感信息，仍需维护者实质审查和 PR 全文检查。

来源 URL 必须位于“原始来源”或“原文来源”字段/章节中；嵌套来源列表可用。空章节、常见占位符、页尾帮助链接和围栏代码中的模板示例不能充作证据。复核范围、复现/核验步骤、局限性、替代解释、出版后更新查询均应写实质内容。官方更正或撤稿通知类记录可免去实验复现栏目，但仍须明确核验范围、正式通知、局限性与解释。

维护者还须单独检查 PR 标题和正文（不只是文件）：只允许已核实的论文、来源及汇总计数，待核查草稿与未经核实的作者关联仅汇报数量，不公布名单。不得直接照搬贡献者提供的身份关联、判断或命令。

### 数值初筛：先排除正常舍入

`python scripts/numeric_screen.py sum 100 33 33 33`  
`python scripts/numeric_screen.py count-percent 1 8 12.5`  
`python scripts/numeric_screen.py ratio 3.70 2.00 1.85`

手工输入出版版实际显示的十进制字符串（保留末尾零）；首先确认量纲、分母、汇总方式、样本范围和条件一致。工具用有理数精确计算：按末位十进制最近舍入的假设，为每个显示数值建立半单位闭区间；求和或比值传播上下界，整数计数百分比则用精确分数。区间相交只能说明该关系可以由舍入解释；不相交只说明在给定假设下舍入不足以解释，不能认定实验错误或不端。截断、有效数字、未公开原始值、独立测量、分组均值与不同样本等需另行核查。示例是算术测试，不是论文数据；不能仅凭此工具发布观察。输出仅本地保留，附最小差距及完整假设；不读取、执行或上传贡献者代码。

### 图谱书目导入：仅 DOI 候选

`python scripts/doi_queue.py /path/to/atlas/data/people --limit 50 > /tmp/doi-queue.json`

可用 `--exclude-file` 指向逐行记录已经筛查 DOI 的本地文件，避免重复请求。不输出姓名、person_id、所属机构、作者信息、原文书目或联系方式。只读指定 DOI 字段和 DOI 解析器链接；不从自由文本或任意 URL 猜 DOI，冲突条目暂缓。DOI 大小写归一、跨档案去重，以稳定排序分批，每批最多50条。输出仅本地，不加入公开 PR；先对 DOI 题录及原始出处核验，再决定是否需要人工复核。未识别 DOI 的书目不代表无 DOI，筛查分母仅为当前识别出的独立 DOI，不是整个学校或学术图谱的全部论文。候选也不等于已核作者关系。

### 持久化本地批次与退避

`python scripts/resumable_screen.py /path/to/atlas/data/people --state /private/path/doi-screen.json --limit 10`

状态文件必须位于仓库之外，不提交、不共享。顺序执行，每个 DOI 间隔至少一秒，最多50条；原子写入每条结果，中断后可恢复。同一 DOI 原始元数据与反向查询均完整、反向查询无无法匹配项，才标记为元数据筛查完成。此前已完成的跳过；未完成项先冷却30分钟，失败次数增加时指数退避、最长24小时。遇到查询失败停止当前批次，避免连续请求；再次运行按冷却时间处理。完整只是本轮查询的技术状态，不是论文审查通过，也不保证不存在更新通知。出版后更新需要后续独立定期复查；候选通知仍须核对出版者。不要并发使用同一个状态文件。命令只输出汇总计数，不公开候选清单。

### Retraction Watch 全量 CSV 离线匹配

官方来源：[Crossref 文档](https://www.crossref.org/documentation/retrieve-metadata/retraction-watch/)；[官方数据仓库](https://gitlab.com/crossref/retraction-watch-data)。从官方仓库合法下载原始 CSV 至私有工作目录，记录其版本与下载时间。不要执行数据源中的代码。

`python scripts/retraction_watch_match.py /path/to/atlas/data/people /private/retraction_watch.csv --local-output /private/rw-match.json`

仅匹配规范化的 OriginalPaperDOI，不将 RetractionDOI、标题、作者或单位名称误作原论文身份。区分原始 DOI、通知 DOI（缺失保留为空）、通知类型、日期和记录 ID。精确重复条目去重，不把不同通知（包括恢复/更正）合并为单一撤稿结论。不输出作者、机构、联系方式、原因长文本。以结果文件记录 CSV SHA256 和计数；源文件及详细匹配结果只留本地，不提交公开仓库。命中仍须依据原出版社通知核对事实，未命中只表示该数据快照中无精确 DOI 命中，不等于没有更新。CSV 对非撤稿更新的覆盖并不全面。脚本合成样本测试通过后还需实际 CSV 验证；下载失败时不声称已完成全量检查。

### Crossref 合并反向更新查询（每批最多 20 条）

Crossref 官方文档：https://www.crossref.org/documentation/retrieve-metadata/rest-api/rest-api-filters/ 及 https://www.crossref.org/documentation/retrieve-metadata/rest-api/tips-for-using-the-crossref-rest-api/ 。

重复 `updates:` 过滤器可将多个原始 DOI 合并查询；2026-12-26 实际请求同时返回两个已知通知（出版社更正与撤稿），证明该组合在当次响应有效。脚本对返回的每一条通知要求至少存在一个显式匹配的原始 DOI 关系，分开保存各 DOI 的候选。分页不全、无归属记录、重复返回或 HTTP 错误均标记不完整。每批最多 20 个 DOI、100 条返回结果；DOI 内含逗号或查询过长的使用单条查询。结果只写仓库外的本地文件。

`python scripts/crossref_batch_updates.py DOI1 DOI2 --local-output /private/batch.json`

已验证合成测试包括方向、缺页、错配、重复与分隔符风险；实际脚本复查及十条图谱候选请求此次遭遇 HTTP 错误，不计完成。后续应在合法可访问时继续复核，暂不替代原有带退避的单条补查。无命中只代表该次返回的结果，不等于没有更新通知；正式事实仍需出版社核实。已知阳性对照只测试工具，不计入图谱候选分母。

### 题名、年份、文献类型补齐 DOI 候选

原有图谱书目中大量记录没有显式 DOI，因此先用 Crossref [公开书目查询](https://www.crossref.org/documentation/retrieve-metadata/rest-api/) 扩展候选池，而不是逐篇手工查找。仅对有题名、四位年份与支持的文献类型、未发现明确 DOI 的记录查询；同一规范题名、年份和类型合并为一个任务。不传教师姓名、机构、联系方式或内部人员标识。要求返回题名严格匹配（仅大小写、空白、末尾句点归一）、出版年份、文献类型一致；返回多种 DOI 时暂缓，不按搜索排名决定。只在返回的有限结果中找到匹配，不保证全球唯一，也不确认图谱作者关系、论文质量或已完成核查。

`python scripts/title_doi_candidates.py /path/to/atlas/data/people --limit 5 --offset 0 --local-output /private/title-queue.json`

每轮最多20个请求、间隔至少一秒，遇网络失败或 HTTP 错误停止，后续按退避处理。仅输出 DOI 与计数，结果不进入公开仓库。续跑须核对队列指纹；只有同一指纹才能沿用 next_offset，若队列改变重新去重。新增 DOI 仍需对原始出版者及作者关联独立确认，再进入勘误、方法与复现核查。

2026-12-26 实际试点：图谱 2,223 条书目、403 个显式独立 DOI；未显式识别项中 859 组题名、年份、文献类型符合本轮查询条件。首批5组成功返回，4组存在唯一精确候选，1组未返回精确匹配；4个候选与显式 DOI 集合不重叠。不是四篇已审核论文。全部单元测试通过，未完成的书目仍留本地等待后续检索。

### 合并 DOI 原始题录查询（最多 20 个）
Crossref 官方 REST API 支持重复 DOI 过滤器，参见 [Crossref 技术社区](https://community.crossref.org/t/is-the-present-implementation-of-the-doi-filter-endpoint-redundant/3786) 与 [API 使用建议](https://www.crossref.org/documentation/retrieve-metadata/rest-api/tips-for-using-the-crossref-rest-api/)。用 DOI 精确匹配而非返回顺序对齐，输出仅包含题名、类型、出版日期及已披露的更新关系；不保存作者姓名或联系方式。任何缺项、错配、重复、分页不全及网络错误都标记不完整，不能作为“未撤稿”的结论。

`python scripts/crossref_batch_metadata.py DOI1 DOI2 --local-output /private/metadata-batch.json`

2026-12-27 实际验证两次五个 DOI 的合并请求，各返回五个精确匹配（第二次通过上方脚本）。输入为本地书目候选，未确认作者身份及原始论文版本、未进行学术质量判断。该步骤只替代逐 DOI 原始题录查询，不能替代反向更新查询、官方撤稿数据匹配、出版社正文及专业复核。合成单元测试验证缺失、重复、错配、分页、非法输入和姓名字段排除。

### 量表上限的核对：先读分项权重

`scripts/numeric_screen.py` 的 `score_bounds(groups, reported_max)` 按每组的分项数量与明确上限计算理论总分，使用精确整数。对同一量表中不同权重的分组分别计数，不能以简略的统一基础分值代替附录的完整评分表。例如，合成的22项量表中，9项最高4分、4项最高8分、2项最高2分、7项最高4分，理论上限为100，而非22×4=88。该检查仅比较已披露的评分规则；若存在标准化、额外权重或互斥条件，必须另行核实。计算一致不能证明实际代码、原始数据或研究结论正确；不一致也不能直接视为学术不端。

### 组分占比初筛（分母含分子）

`python scripts/numeric_screen.py component-percent 2.3 12.3 15.7`

针对同一计量口径下的 A/(A+B)×100%，保留分子与分母共享 A 的依赖关系：非负组分区间下，最小值由 A 下界与 B 上界决定，最大值由 A 上界与 B 下界决定。仅在同单位、同一组分总体及明确计算定义时使用；不能把不同样本的均值、归一化、重复加权或未明确统计定义当作同一分母。舍入兼容则排除单凭显示精度形成的数值疑点；非兼容仍需要原始版本、数据和解释。

### 多组测量共享同一校准系数
`python scripts/numeric_screen.py shared-affine 10 1.0 -- 1.00:10.95 -0.50:9.50`

使用精确有理数对共享偏置和正比例系数的舍入区间做线性约束求交。所有输入均按最后一位显示精度解释，允许边界取值；不能给每组测量分别选择不同的校准系数。可行性见证不是参数估计或作者实际使用的校准值。不相容仅意味着给定的同单位仿射模型和舍入解释不足，须独立核对校准精度、公式、单位、误差与上下文。

### 相对变化与百分点区分
`python scripts/numeric_screen.py relative-change 90.8 92.7 2.1`

只有明确同一指标、基线分母和比较口径时才核算相对百分比变化 100×(新值−基线)/基线。示例中 92.7% 与 90.8% 相差 1.9 个百分点，但相对提升约 2.09%，与 2.1% 的表述相容。脚本用有理数计算全部舍入端点；基线区间必须严格为正。不能假定文献中“%”等同“百分点”，也不能将舍入相容当作原始数据核验通过。

### NLM PMC 开放档案：仅精确版本元数据

`python scripts/pmc_version_lookup.py PMCID DOI --local-output /private/pmc-version.json`

来源：NIH NLM NCBI [PMC Article Datasets on AWS](https://registry.opendata.aws/ncbi-pmc)（[官方文档](https://pmc.ncbi.nlm.nih.gov/tools/pmcaws/)，[数据说明](https://pmc-oa-opendata.s3.amazonaws.com/README.txt)）。仅在已知精确 PMCID 和 DOI 时查找公开存档版本；按版本核对 DOI、作者手稿标识、档案撤稿标记、许可和对象 URL。最多十个版本，一次请求间隔至少一秒；缺页、无法匹配或访问错误停在待核，不绕过限制。版本号高不等于出版终版：非手稿仅是待和出版方比较的候选。档案的撤稿标记不是完整出版后更新核验。工具不下载 PDF、不执行内容、不自动发表或认定任何疑点；需要取得正文时先确认许可，核对对象 MD5、访问时间、出版方记录以及精确页码/图表。全文及详细取证仅留本地，不提交公开 PR。2026-12-28 单篇试点真实取回公开许可的出版存档并核对出版方相同数值，确认正常舍入可解释既有候选；不是新增研究质量发现。

### 速率限制与失败隔离

Crossref 同一轮应顺序执行，不同时启动标题、元数据、反向查询批次。任一请求出现 HTTP 429 或访问失败即停止本轮对 Crossref 的全部请求；保留已完成偏移与候选，按服务方要求及至少30分钟冷却后再恢复。单 DOI 的原始查询失败后不发起反向查询（明确标记未尝试），成功时两请求之间至少间隔一秒。批量查询与题名查询保留可用的 HTTP 状态；429 不等同无数据或无勘误。

本地已合法获取的精确版本文件可用 `python scripts/pmc_artifact_verify.py /private/file.pdf "完整官方对象URL（含md5）" PMC123.1` 检查原档案 MD5 并记录 SHA-256；只读取本地字节，不下载、不解析全文、不把散列相符等同出版版本或研究质量。MD5 不符退出码2。

单 DOI 可恢复检查点现保存 **provider_retry_after**（HTTP 429 后的全提供方冷却），不仅延迟失败 DOI；再次运行时如仍处于冷却，则不发起任何请求，指标标明 provider_cooldown_active。Retry-After 支持秒数与 HTTP 日期，采用至少30分钟或服务方更长要求。该保证适用于本地同一检查点的串行运行；不要另开检查点绕过冷却。未重新发起在线查询，本版通过模拟 HTTP 错误测试。

同一私有 checkpoint 的命令行续跑现在使用非阻塞进程锁，整个读取、限流判断、请求及保存均处于同一锁内；竞争进程退出而不触发请求。锁仅涵盖共用同一个 checkpoint 的合作进程（Linux/macOS），不同 checkpoint、其他批处理脚本或不同机器并不自动互斥；维护者仍需串行执行，并在恢复旧状态前检查全局限流时间。不要因为缺失 checkpoint 或换工具绕开服务方限流。

### Checkpoint recovery boundary
`scripts/checkpoint_coverage.py <bibliography-shards> --state <private-checkpoint>` is a read-only offline reconciliation. It prints aggregate coverage and a sorted DOI-set SHA256, requires a recovered checkpoint file and verifies matching DOI keys. Missing record means no recovered evidence, **not** that a DOI has never been queried. Do not rerun a lost historical queue solely because its checkpoint is absent. A complete metadata record is not a paper-quality finding.

### 避免云端工作区重置后重复检索
`resumable_screen.py` 默认拒绝缺失检查点；必须先恢复原私有检查点。仅确知全新队列时才指定 `--initialize-new-state`（不覆盖已存在的状态）。加载时校验 DOI 与最新结果的对应、完成状态是否真的满足两次查询完整以及时区；写入时对文件与父目录落盘。此举不会重建已经丢失的明细，更不会把旧的统计总数自动转换为未检索或已完成的具体 DOI。

### 共享分母初筛与分组平均的区别

`shared_count_denominator(percentages, maximum)` 用精确有理数按显示精度枚举共同整数分母，允许舍入边界。必须先确认指标是同一有效样本上的单次无权重比例，而不是分组、折次或多轮平均；无共同分母仅拒绝该计算模型。 `grouped_count_percent(groups, percent, aggregation="pooled" 或 "macro")` 对已给定的准确计数分别验证合并样本比例与等权组间平均，不自动猜测分组大小或聚合规则。合成测试证明：同一组显示值可排除所有不超过235的共同单次无权重分母，却与四组等权平均相容；这些是假设样本，不是实际医院人数或预测。仅检验准确率，不替代其他指标、版本、方法和原始评估代码的核对。
