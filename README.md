# Vocab Desk

Windows 桌面生词本，使用 PySide6 Qt Widgets 和 SQLite。支持十种语言、窗口置顶和离线录入。

在首页选择语言，点击单词本卡片进入。自建单词本可通过卡片右上角菜单改名或删除。删除时，词条和复习记录会移到同语言的默认单词本。

- 点击「添加单词」展开录入区，收起时保留当前草稿。输入 `apple, banana，cat` 后点「批量添加」，逐词核对译文，再点「保存并下一个」。可跳过或提前结束。
- 同一语言内单词不重复。搜索只查看当前单词本，排序使用首次添加时间。双击词条或选中后点「编辑」，即可在原行修改单词和释义，点「保存修改」提交或「取消」放弃。
- 「启动复习」可选 10、20、50、全部或自定义数量。默认选 20，词数不足 20 时默认选「全部」。选择「自定义」后才显示数字输入框，开始按钮显示实际数量。复习次数少的词先出现，同次数随机，单轮不重复。只有点「下一个」才计次。中途退出保留已完成记录，下次重新抽词。

## 运行与测试

在项目根目录使用 Python 3.11 或以上版本和 PowerShell。PySide6 Essentials 包含所需的 Qt Widgets 和 SVG 模块。

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m vocab_desk
```

测试使用临时词库和模拟翻译。第二条命令需要桌面环境。

```powershell
python -m unittest discover -s tests -v
python -m unittest tests.gui_smoke tests.gui_batch -v
```

## Windows 打包

```powershell
python -m pip install pyinstaller
python package.py
```

启动 `dist\VocabDesk\VocabDesk.exe`。分发时保留整个目录，包括 Qt 插件和 SSL 附加证书文件。

## 数据与翻译

词库位于 `%LOCALAPPDATA%\VocabDesk\vocab.db`，设置为同目录的 `config.json`。缺少 LOCALAPPDATA 时回退到用户主目录下的 `.vocabdesk`。升级旧库会先生成 `vocab.before-v1-时间戳.db` 备份，再把旧词按语言归入默认单词本。

查询仅向 MyMemory 逐词发送待查文本和语言对。匿名免费额度为每天 5,000 字符，单次最多 500 个 UTF-8 字节。机器译文仅供参考，可修改后保存。
