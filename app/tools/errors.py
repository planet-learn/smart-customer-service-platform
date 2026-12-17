"""工具错误分类：参数错误、查无记录、系统错误各走不同回退话术。"""


class ToolError(Exception):
    def __init__(self, kind: str, message: str) -> None:
        super().__init__(message)
        self.kind = kind
