# Vocab Desk

Vocab Desk 是一款可以置顶的 Windows 桌面生词本。阅读时把它放在文档旁边，遇到生词随手记下，也可以一次粘贴多个单词或短语，逐条检查中文释义后再保存。

词库保存在本机，无需注册。**离线也可以录入、搜索、编辑和复习**。在线查词默认使用免密钥的 MyMemory，也可以接入自己的大模型服务。

<p align="center">
  <img src="docs/images/notebooks.png" width="47%" alt="单词本首页，按语言查看默认单词本、阅读摘录和旅行英语">
  <img src="docs/images/batch.png" width="47%" alt="批量录入中，正在确认第一个单词 horizon 的中文释义">
</p>

*截图使用示例词库和模拟译文。*

## 快速开始

准备 Windows、Python 3.11 或更高版本和 Git。在 PowerShell 中运行以下命令。

```powershell
git clone https://github.com/Mottleland/VocabDesk.git
cd VocabDesk
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m vocab_desk
```

以后只需在项目目录运行最后一条命令。仓库提供源码，如需独立运行的 EXE，请参阅 [Windows 打包](#windows-打包)。

## 从录入到复习

1. **选择单词本。** 在首页选择语言，打开默认单词本，或按阅读材料、课程等新建单词本。支持英语、西班牙语、法语、德语、日语、韩语、葡萄牙语、意大利语、俄语和荷兰语。
2. **录入生词。** 点击「添加单词」，输入单词后点「查询释义」，也可以直接填写中文。核对后点「保存生词」。收起录入区会保留当前草稿。
3. **查找和修改。** 在当前单词本内搜索单词或中文释义。鼠标悬停可查看完整内容，双击词条可在原行编辑。列表按首次添加时间排序，修改释义不会改变顺序。
4. **开始复习。** 点击「启动复习」，选择 10、20、50、全部或自定义数量。先回想词义，再点「显示中文释义」。只有点击「下一个」才会计入一次复习。

同一语言下的同一个词只保存一份。如果它已在其他单词本，程序会提示所在位置。删除自建单词本时，其中的词条和复习记录会转入同语言的默认单词本。

### 批量录入

试试在单词框中粘贴下面这行词条。

```text
horizon, in the distance，drift, tranquil
```

中英文逗号都可以分隔词条，短语中的空格会保留。点「批量添加」确认后，按输入顺序核对每条释义。可以修改后点「保存并下一个」，也可以跳过或提前结束。**只有已确认的词条会写入词库。**

| 翻译引擎 | 批量查询方式 |
| --- | --- |
| MyMemory（默认） | 逐词请求，处理完当前词再查询下一个。单次查询内容上限为 500 个 UTF-8 字节。 |
| 大模型 API | 去重后，将本批尚未入库的词合并成一次请求。按编号和原词匹配译文，按输入顺序展示。 |

AI 批量请求的输出上限为「每词 Token × 新词数」，整批最多 8,192 Token。若模型漏译、返回内容被截断或原词不匹配，未匹配的词可以单独查询、手填或跳过。程序不会自动补发请求。

### 均衡复习

默认复习 20 个词，词数不足 20 时默认选择全部。每轮从当前单词本中优先抽取复习次数较少的词，同次数组内随机，单轮不重复。

例如，选 10 个词时，如果有 6 个词从未复习，另有 8 个词复习过一次，程序会先展示这 6 个，再从那 8 个词中随机抽取 4 个。中途退出会保留已完成的次数，下次开始时会根据最新记录重新抽取。

## 翻译服务

点击任意页面右上角的齿轮打开「全局设置」。选择「大模型 API」后，选定服务商并填写 API Key，点击「保存设置」。设置对所有语言和单词本生效。

| 服务商 | 接口与设置 |
| --- | --- |
| 阿里云百炼 Qwen | 选择新加坡或北京，使用对应地域的密钥。 |
| DeepSeek、Groq、OpenRouter | 使用内置的 OpenAI Chat Completions 兼容预设。 |
| Gemini | 使用 Gemini 原生 REST 接口。 |
| 自定义 | 支持 OpenAI Chat Completions 兼容服务。在「高级设置」填写 Base URL 前缀和 Model ID，程序自动追加 `/chat/completions`。 |

- **连接测试**会发送一次示例词 `hello`，可能消耗额度或产生费用。模型可用性和定价由服务商决定。
- **高级设置**可修改接口地址、模型、超时时间和每词 Token 上限。远程地址要求 HTTPS，仅本机回环地址允许 HTTP。请勿把密钥写入 URL。
- **请求失败**时，程序不会自动重试、切换模型或服务商。可以手动填写释义，或点击「本次用 MyMemory」进行单次查询。

## 数据与隐私

词条和复习记录使用 SQLite 存储。打开资源管理器，在地址栏输入 `%LOCALAPPDATA%\VocabDesk` 即可查看数据目录。缺少 `LOCALAPPDATA` 时使用用户主目录下的 `.vocabdesk`。

| 保存位置 | 内容 |
| --- | --- |
| `vocab.db` | 单词本、词条、创建时间和复习记录 |
| `config.json` | 窗口位置、尺寸、置顶状态、上次语言和非敏感翻译设置 |
| `vocab.before-v1-时间戳.db` | 首次迁移旧版词库前自动生成的备份 |
| Windows 凭据管理器 | 由 `keyring` 保存的 API Key，按服务商、地域和接口地址区分 |

备份或迁移时，先退出程序，再复制词库和配置文件。换电脑后需要重新填写密钥。点击设置中的「删除」会立即删除当前接口的凭据。

在线查询会向所选服务发送待查词条及语言信息。大模型请求还包含固定词典指令。AI 批量录入在确认后就会发送整批新词，即使之后跳过某一条。程序不会上传整本词库或复习记录。

## 开发与测试

界面使用 PySide6 Qt Widgets，网络请求通过 Python 标准库 `urllib` 在后台线程执行。测试使用临时词库和模拟请求，无需真实 API Key。第二条命令需要可交互的 Windows 桌面。

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m unittest tests.gui_smoke tests.gui_batch tests.gui_settings -v
```

## Windows 打包

安装好项目依赖后，先关闭正在运行的打包版，再在项目根目录运行以下命令。

```powershell
.\.venv\Scripts\python.exe -m pip install pyinstaller
.\.venv\Scripts\python.exe package.py
```

双击 `dist\VocabDesk\VocabDesk.exe` 启动。分发时请保留整个 `dist\VocabDesk` 目录，程序依赖同目录下的 `_internal` 文件夹。
