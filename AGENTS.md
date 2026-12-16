# Vocab Desk 开发约束

- 使用 Python 3.11+、PySide6 Qt Widgets、QSS 和标准库 SQLite、urllib。界面使用布局管理器。
- 默认 MyMemory，大模型由用户显式启用。按协议适配服务，禁止自动重试、切换服务商或模型。不得引入未经确认的账号和云服务。
- API Key 只通过 keyring 的 Windows 凭据管理器保存，禁止明文落盘、写日志或作为 URL 参数。网络测试使用模拟响应。
- 翻译和连接测试在 QThread 中执行，通过信号回到主线程更新控件。AI 批量查询只合并用户确认的新词，按编号和原词校验匹配。MyMemory 逐词串行查询。两种模式都逐词确认保存，忽略过期响应。
- 用户数据目录固定，SQL 参数化。升级前用 SQLite 备份，版本化迁移须可回滚、可重复。
- 同语言规范化单词唯一。默认单词本不可改名或删除，删除自建本时将词条和复习记录迁回默认本。
- 复习限当前单词本，按次数升序、组内随机抽足指定数量，本轮列表固定且不重复。仅“下一个”计次。
- 修改功能后运行 `python -m unittest discover -s tests -v`，桌面回归运行 `python -m unittest tests.gui_smoke tests.gui_batch tests.gui_settings -v`。
- 修改启动、依赖或打包方式时同步更新 README。仅长期约束变化时更新本文。
