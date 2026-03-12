class Analyzer:
    """
    Analyzer 基类。

    所有分析器都应继承它，并实现 analyze(portfolio) 方法。
    analyze() 应返回一个 dict，里面放分析结果。

    设计目标：
    - 把结果分析和账户记账分离
    - 允许一个回测挂多个分析器
    """

    name = "base"

    def analyze(self, portfolio) -> dict:
        raise NotImplementedError("Analyzer subclasses must implement analyze()")