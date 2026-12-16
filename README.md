# 词汇浮窗 · Vocab Desk

Windows 桌面生词本，支持置顶、十种语言分类、中文释义查询、编辑和搜索。离线时可手动录入和管理词条。

在单词框输入 `apple, banana，cat`，点击「批量添加」并确认。每个词单独查询，核对或修改释义后点击「保存并下一个」。遇到已有词可跳过或载入编辑。随时结束只保留已确认的修改。汇总中的重复数包含批内重复和库中已有词，失败数只统计查询失败且最终未保存的词。

## 运行与测试

使用带 Tcl/Tk 的 Python 3.11 或更高版本。运行时仅使用标准库。在项目根目录执行以下 PowerShell 命令。

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m vocab_desk
```

```powershell
python -m unittest discover -s tests -v
python -m unittest tests.gui_smoke tests.gui_batch -v
```

第二条测试需可交互桌面。测试使用临时数据库，模拟网络请求。

## Windows 打包

在已激活的虚拟环境中执行。

```powershell
python -m pip install pyinstaller
python package.py
```

打包脚本会一并收集当前 Python 的 SSL 模块所需的附加证书文件（如有）。运行 `dist\VocabDesk\VocabDesk.exe`，移动或分发时请保留整个 `VocabDesk` 文件夹。

## 数据与翻译

词条保存在 `%LOCALAPPDATA%\VocabDesk\vocab.db`，窗口设置保存在同目录的 `config.json`。缺少 LOCALAPPDATA 时使用用户主目录下的 `.vocabdesk`。

点击查询时仅向 MyMemory 发送当前单词及语言对。匿名免费额度为每天 5,000 字符，单次最多 500 个 UTF-8 字节。机器翻译仅供参考，可修改后手动保存。
