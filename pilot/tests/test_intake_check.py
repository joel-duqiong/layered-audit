"""入库体检的三态守卫 —— 四个分支都必须真被覆盖，否则这个工具只是好看的打印。

对应纪律：不知道不许说成可以；「仓库的问题」和「本管道的缺口」必须分开报。
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

_PILOT = Path(__file__).resolve().parents[1]
TOOL = _PILOT / "intake_check.py"


def _mk(root: Path, files: dict[str, str]) -> Path:
    for rel, content in files.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")
    return root


def _run(repo: Path) -> tuple[int, dict]:
    r = subprocess.run(
        [sys.executable, str(TOOL), str(repo), "--json"],
        capture_output=True, text=True, timeout=60,
    )
    return r.returncode, json.loads(r.stdout)


def test_full_repo_is_deliverable(tmp_path):
    repo = _mk(tmp_path, {
        "pom.xml": "<project><properties><java.version>21</java.version></properties>"
                   "<dependency>spring-boot-starter-parent<version>3.3.7</version></dependency></project>",
        "src/main/java/x/OrderService.java":
            "import jakarta.servlet.*;\n@Service\npublic class OrderService {\n"
            "  @Transactional void a(){}\n  @NotNull String x;\n}\n",
        "src/main/resources/db/migration/V1__init.sql":
            "CREATE TABLE orders (id BIGSERIAL, price_cent INT CHECK (price_cent >= 0));\n",
        "Dockerfile": "FROM eclipse-temurin:21\n",
        "target/classes/x/OrderService.class": "",
    })
    code, rep = _run(repo)
    assert code == 0, rep
    assert rep["product"] == "可做业务实现验证"
    assert rep["layers"]["判据层"]["status"] == "OK"
    assert rep["layers"]["字节码层"]["status"] == "OK"
    assert "3" in rep["spring_generation"]


def test_xml_only_repo_counts_xml_as_oracle_source(tmp_path):
    # 纯 XML 的 SSM 工程：XML 现在是第四个判据来源，不能再判 BLOCKED
    files = {"pom.xml": "<project/>",
             "src/main/java/x/UserService.java": "public class UserService { void add(){} }\n"}
    for n in ("spring-mvc.xml", "applicationContext.xml", "dao.xml", "tx.xml", "service.xml"):
        files[f"src/main/webapp/WEB-INF/{n}"] = "<beans><bean id='x' class='com.old.X'/></beans>"
    repo = _mk(tmp_path, files)

    code, rep = _run(repo)
    assert code == 2, rep
    assert rep["product"] == "只能做结构分析"  # 缺实测层入口
    assert rep["layers"]["判据层"]["status"] == "缩水", rep["layers"]["判据层"]
    assert "XML" in rep["layers"]["判据层"]["evidence"]
    assert rep["layers"]["字节码层"]["status"] == "待编译", "有构建文件却没产物，只能说待编译"
    assert any("xml_extract" in n for n in rep["notes"]), "必须说明 XML 已覆盖到哪一层"
    assert any("尚未覆盖" in n for n in rep["notes"]), "未覆盖的部分也要说"


def test_xml_plus_runtime_is_partial(tmp_path):
    repo = _mk(tmp_path, {
        "src/main/java/x/A.java": "public class A {}\n",
        "src/main/resources/mapper/M.xml": "<mapper namespace='com.o.D'><select id='a'>select * from t</select></mapper>",
        "Dockerfile": "FROM eclipse-temurin:21\n",
    })
    code, rep = _run(repo)
    assert code == 2, rep
    assert rep["product"] == "只能做部分验证（判据来源单一）"
    assert rep["layers"]["判据层"]["status"] == "缩水"


def test_no_java_is_not_investable(tmp_path):
    _mk(tmp_path, {"README.md": "nothing here"})
    code, rep = _run(tmp_path)
    assert code == 1, rep
    assert rep["product"] == "不建议投入"
    assert rep["layers"]["结构层"]["status"] == "BLOCKED"


def test_single_oracle_source_is_partial_not_ok(tmp_path):
    # 只有 DDL 一个来源 —— 不能报「可做业务实现验证」，只能报部分
    repo = _mk(tmp_path, {
        "src/main/java/x/Foo.java": "public class Foo { void a(){} }\n",
        "src/main/resources/db/migration/V1__init.sql": "CREATE TABLE t (id BIGSERIAL);\n",
        "Dockerfile": "FROM eclipse-temurin:21\n",
    })
    code, rep = _run(repo)
    assert code == 2, rep
    assert rep["product"] == "只能做部分验证（判据来源单一）"
    assert rep["layers"]["判据层"]["status"] == "缩水"
