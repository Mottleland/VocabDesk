# Vocab Desk 开发约束

- 固定使用 Python 标准库、Tkinter/ttk、SQLite 和 urllib。运行时无第三方依赖。
- 不引入付费接口、密钥、账号、云端依赖或未经确认的大功能。
- 网络请求在后台线程执行，通过队列传递结果，只有主线程可操作 Tk 控件。
- 数据库放在用户数据目录，SQL 使用参数化查询。
- 功能修改后运行 `python -m unittest discover -s tests -v`。
- 启动、依赖或打包方式变化时同步更新 README。
- 仅在架构、数据结构、关键命令或长期约束改变时更新本文。
