# Vocab Desk 开发约束

- 使用 Python 3.11+、PySide6 Qt Widgets、QSS 和标准库 SQLite、urllib。界面使用布局管理器。
- 不增加付费接口、密钥、账号、云端依赖或未经确认的大功能。
- MyMemory 查询在 QThread 中执行，通过信号回到主线程更新控件。批量查询串行、逐词确认保存，忽略过期响应。
- 用户数据目录固定，SQL 参数化。升级前用 SQLite 备份，版本化迁移须可回滚、可重复。
- 同语言规范化单词唯一。默认单词本不可改名或删除，删除自建本时将词条和复习记录迁回默认本。
- 复习限当前单词本，按次数升序、组内随机抽足指定数量，本轮列表固定且不重复。仅“下一个”计次。
- 修改功能后运行 `python -m unittest discover -s tests -v`，桌面回归运行 `python -m unittest tests.gui_smoke tests.gui_batch -v`。
- 修改启动、依赖或打包方式时同步更新 README。仅长期约束变化时更新本文。
