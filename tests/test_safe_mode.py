"""safe_mode 모듈 테스트."""
from src import safe_mode


# --- 마스킹 -----------------------------------------------------------

def test_mask_anthropic_key():
    text = "key = sk-ant-abcdef1234567890ABCDEFXYZ1234567"
    masked, counts = safe_mode.mask_secrets(text)
    assert "sk-ant-" not in masked
    assert "[MASKED:ANTHROPIC_KEY]" in masked
    assert counts.get("anthropic_key") == 1


def test_mask_openai_key():
    text = "OPENAI = sk-abcdef1234567890ABCDEFGHIJKL"
    masked, counts = safe_mode.mask_secrets(text)
    assert "[MASKED:OPENAI_KEY]" in masked
    assert counts.get("openai_key") == 1


def test_mask_github_pat():
    text = "TOKEN=ghp_abcdef1234567890abcdef1234567890ABCD"
    masked, counts = safe_mode.mask_secrets(text)
    assert "[MASKED:GITHUB_TOKEN]" in masked
    assert counts.get("github_pat") == 1


def test_mask_aws_akid():
    text = "aws_access_key_id = AKIAIOSFODNN7EXAMPLE"
    masked, counts = safe_mode.mask_secrets(text)
    assert "[MASKED:AWS_AKID]" in masked


def test_mask_email():
    text = "contact: alice@example.com and bob.smith@corp.io"
    masked, counts = safe_mode.mask_secrets(text)
    assert "alice@example.com" not in masked
    assert "bob.smith@corp.io" not in masked
    assert counts.get("email") == 2


def test_mask_jwt():
    text = "Authorization: Bearer eyJabc.eyJdef.signxyz123"
    masked, counts = safe_mode.mask_secrets(text)
    assert "[MASKED:JWT]" in masked


def test_mask_private_key_block():
    text = (
        "header\n"
        "-----BEGIN RSA PRIVATE KEY-----\n"
        "MIIBAAKCAQEAxxxxxx\n"
        "-----END RSA PRIVATE KEY-----\n"
        "footer\n"
    )
    masked, counts = safe_mode.mask_secrets(text)
    assert "MIIBAAKC" not in masked
    assert "[MASKED:PRIVATE_KEY_BLOCK]" in masked
    assert "header" in masked
    assert "footer" in masked


def test_mask_generic_token_assignment():
    text = 'password="my_super_secret_value_1234"'
    masked, counts = safe_mode.mask_secrets(text)
    assert "my_super_secret_value_1234" not in masked
    assert "[MASKED:SECRET]" in masked


def test_mask_nothing_to_mask():
    text = "def foo(x):\n    return x + 1\n"
    masked, counts = safe_mode.mask_secrets(text)
    assert masked == text
    assert counts == {}


# --- diff 잘라내기 ----------------------------------------------------

SAMPLE_DIFF = """diff --git a/f1.py b/f1.py
index 111..222 100644
--- a/f1.py
+++ b/f1.py
@@ -1,2 +1,3 @@
 line1
+added1
 line2
diff --git a/f2.py b/f2.py
index 333..444 100644
--- a/f2.py
+++ b/f2.py
@@ -1,1 +1,2 @@
 hello
+world
diff --git a/f3.py b/f3.py
index 555..666 100644
--- a/f3.py
+++ b/f3.py
@@ -0,0 +1,1 @@
+brand new
"""


def test_split_diff_by_file():
    blocks = safe_mode._split_diff_by_file(SAMPLE_DIFF)
    assert len(blocks) == 3
    assert blocks[0].startswith("diff --git a/f1.py")
    assert blocks[1].startswith("diff --git a/f2.py")
    assert blocks[2].startswith("diff --git a/f3.py")


def test_truncate_diff_by_files():
    truncated, fcut, lcut = safe_mode.truncate_diff(SAMPLE_DIFF, max_files=2, max_lines=1000)
    assert fcut is True
    assert lcut is False
    assert "f3.py" not in truncated
    assert "f1.py" in truncated and "f2.py" in truncated


def test_truncate_diff_by_lines():
    truncated, fcut, lcut = safe_mode.truncate_diff(SAMPLE_DIFF, max_files=10, max_lines=5)
    assert lcut is True
    assert "[TRUNCATED:" in truncated
    assert len(truncated.splitlines()) <= 7  # 5 + 잘림 표시 라인 1~2개


def test_truncate_diff_no_change():
    truncated, fcut, lcut = safe_mode.truncate_diff(SAMPLE_DIFF, max_files=10, max_lines=1000)
    assert fcut is False
    assert lcut is False
    assert truncated == SAMPLE_DIFF


# --- 통합 -------------------------------------------------------------

def test_apply_safe_mode_disabled():
    diff = "diff --git a/x b/x\nsk-ant-abcdefghij1234567890XYZABCDE"
    cfg = safe_mode.SafeModeConfig(enabled=False)
    out, report = safe_mode.apply_safe_mode(diff, cfg)
    assert out == diff
    assert report.masked_counts == {}


def test_apply_safe_mode_enabled_full():
    # 민감정보를 첫 블록 *내부*에 둬야 잘림 후에도 마스킹 검증 가능
    diff_with_secret = """diff --git a/secret.env b/secret.env
index 111..222 100644
--- a/secret.env
+++ b/secret.env
@@ -1,1 +1,2 @@
 EXISTING=ok
+ANTHROPIC_API_KEY=sk-ant-abcdefghij1234567890XYZABCDE
""" + SAMPLE_DIFF
    cfg = safe_mode.SafeModeConfig(enabled=True, max_files=2, max_lines=1000)
    out, report = safe_mode.apply_safe_mode(diff_with_secret, cfg)
    # 마스킹 검증
    assert "[MASKED:ANTHROPIC_KEY]" in out or "[MASKED:SECRET]" in out
    assert "sk-ant-abcdefghij" not in out
    # 잘라내기 검증: 4개 파일이 있었으니 max_files=2면 자름
    assert report.files_truncated is True
    assert "f3.py" not in out
