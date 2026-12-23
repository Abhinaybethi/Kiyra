"""Interpret a small Python subset over bounded practice inputs. No eval or exec."""
import ast
import operator
import re

OPS = {ast.In: lambda a, b: a in b, ast.NotIn: lambda a, b: a not in b,
       ast.Add: operator.add, ast.Sub: operator.sub, ast.Mod: operator.mod,
       ast.FloorDiv: operator.floordiv, ast.Eq: operator.eq, ast.NotEq: operator.ne,
       ast.Lt: operator.lt, ast.LtE: operator.le, ast.Gt: operator.gt, ast.GtE: operator.ge}
FUNCTIONS = dict(len=len, sum=sum, min=min, max=max, abs=abs, sorted=sorted,
                 set=set, list=list, reversed=reversed, range=range, all=all, any=any)


def bounded(value):
    if type(value) is int and abs(value) > 10000:
        raise ValueError("integer limit")
    if isinstance(value, (str, list, set, range)) and len(value) > 256:
        raise ValueError("sequence limit")
    return value


def scalar(value):
    if type(value) not in (int, str, bool, type(None)):
        raise ValueError("unsupported nested collection")
    return value


class Returned(Exception):
    pass


class Machine:
    def __init__(self, arg):
        self.env = {"x": arg}
        self.remaining = 4000

    def tick(self):
        self.remaining -= 1
        if self.remaining < 0:
            raise ValueError("step limit")

    def expr(self, node):
        self.tick()
        return bounded(self.value(node))

    def value(self, node):
        e = self.expr
        match node:
            case ast.Constant(value=v) if type(v) in (int, str, bool, type(None)):
                return v
            case ast.Name(id=name):
                return self.env[name]
            case ast.List(elts=items):
                return [scalar(e(n)) for n in items]
            case ast.ListComp(elt=elt, generators=[ast.comprehension(
                    target=ast.Name(id=name), iter=seq, ifs=conditions, is_async=0)]):
                data = e(seq)
                previous = self.env
                self.env = previous.copy()
                result = []
                try:
                    for item in data:
                        self.tick()
                        self.env[name] = item
                        if all(e(c) for c in conditions):
                            result.append(scalar(e(elt)))
                finally:
                    self.env = previous
                return result
            case ast.Subscript(value=v, slice=s):
                return e(v)[e(s)]
            case ast.Slice(lower=a, upper=b, step=c):
                return slice(*(e(n) if n else None for n in (a, b, c)))
            case ast.UnaryOp(op=ast.USub(), operand=v):
                return -e(v)
            case ast.UnaryOp(op=ast.Not(), operand=v):
                return not e(v)
            case ast.BinOp(left=a, op=op, right=b):
                return OPS[type(op)](e(a), e(b))
            case ast.Compare(left=a, ops=[op], comparators=[b]):
                return OPS[type(op)](e(a), e(b))
            case ast.IfExp(test=t, body=a, orelse=b):
                return e(a if e(t) else b)
            case ast.Call(func=ast.Name(id=name), args=args, keywords=[]) if name in FUNCTIONS:
                return FUNCTIONS[name](*(e(n) for n in args))
            case ast.Call(func=ast.Attribute(value=v, attr="join"), args=[arg], keywords=[]):
                separator, items = e(v), e(arg)
                if type(separator) is str:
                    return separator.join(items)
        raise ValueError(f"unsupported expression {type(node).__name__}")

    def block(self, statements):
        for stmt in statements:
            self.tick()
            match stmt:
                case ast.Return(value=v):
                    raise Returned(self.expr(v))
                case ast.Assign(targets=[ast.Name(id=name)], value=v):
                    self.env[name] = self.expr(v)
                case ast.AugAssign(target=ast.Name(id=name), op=op, value=v):
                    self.env[name] = bounded(OPS[type(op)](self.env[name], self.expr(v)))
                case ast.If(test=t, body=a, orelse=b):
                    self.block(a if self.expr(t) else b)
                case ast.For(target=ast.Name(id=name), iter=v, body=body, orelse=[]):
                    for item in self.expr(v):
                        self.env[name] = item
                        self.block(body)
                case ast.Expr(value=ast.Call(func=ast.Attribute(value=ast.Name(id=name),
                                                              attr=method), args=args, keywords=[])):
                    obj = self.env[name]
                    if method == "append" and type(obj) is list and len(args) == 1:
                        obj.append(scalar(self.expr(args[0])))
                    elif method == "add" and type(obj) is set and len(args) == 1:
                        obj.add(scalar(self.expr(args[0])))
                    elif method == "reverse" and type(obj) is list and not args:
                        obj.reverse()
                    elif method == "sort" and type(obj) is list and not args:
                        obj.sort()
                    else:
                        raise ValueError("unsupported method " + method)
                    bounded(obj)
                case ast.Expr(value=ast.Constant(value=str())):
                    continue
                case _:
                    raise ValueError(f"unsupported statement {type(stmt).__name__}")

    def run(self, body):
        try:
            self.block(body)
        except Returned as result:
            return result.args[0]
        raise ValueError("missing return")


def check(source, cases):
    if len(source) > 4096:
        return False, "source too long"
    fence = re.search(r"```(?:python|py)?\s*\n(.*?)```", source, re.S | re.I)
    try:
        tree = ast.parse((fence[1] if fence else source).strip())
        if len(tree.body) != 1 or not isinstance(tree.body[0], ast.FunctionDef):
            return False, "expected one function"
        fn = tree.body[0]
        if (fn.name != "solve" or ast.unparse(fn.args) != "x" or fn.decorator_list
                or fn.returns or getattr(fn, "type_params", [])):
            return False, "expected def solve(x)"
        for arg, expected in cases:
            actual = Machine(arg.copy() if isinstance(arg, list) else arg).run(fn.body)
            if type(actual) is not type(expected) or actual != expected:
                return False, f"x={arg!r} expected {expected!r}, got {actual!r}"
        return True, f"{len(cases)} cases passed"
    except (SyntaxError, ValueError, LookupError, TypeError, ArithmeticError, RecursionError) as exc:
        return False, f"unchecked: {type(exc).__name__} {str(exc)[:90]}"
