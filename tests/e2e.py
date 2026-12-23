"""A real Zabbix imports the template and watches two accounts of a stand-in cPanel: one that works, and one whose token is refused."""
import json
import pathlib
import subprocess
import sys
import threading
import time
import urllib.request

import standin

HERE = pathlib.Path(__file__).resolve().parent
YAML = HERE.parent / "template_cpanel_account_http.yaml"
TEMPLATE = "cPanel account by HTTP"
token = None


def zabbix(method, params=(), **named):
    headers = {"Content-Type": "application/json-rpc"}
    if token:
        headers["Authorization"] = "Bearer " + token
    data = json.dumps({"jsonrpc": "2.0", "method": method, "params": named or list(params), "id": 1}).encode()
    with urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:8080/api_jsonrpc.php", data, headers), timeout=120) as answer:
        answer = json.load(answer)
    if "error" in answer:
        raise RuntimeError("%s: %s" % (method, answer["error"]))
    return answer["result"]


def until(what, ready, seconds=180):
    end, last = time.time() + seconds, None
    while time.time() < end:
        try:
            last = ready()
            if last:
                return last
        except (OSError, ValueError, RuntimeError, AssertionError) as error:
            last = error
        time.sleep(3)
    print("Gave up waiting for", what, "-", last)
    for host in zabbix("host.get", output=["host"], selectItems=["key_", "state", "error", "lastvalue"]):
        print(json.dumps(host, indent=1))
    sys.exit(1)


def certificate():
    subprocess.run(["openssl", "req", "-x509", "-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:prime256v1", "-nodes", "-days", "2", "-subj", "/CN=cpanel",
                    "-addext", "subjectAltName=DNS:host.docker.internal", "-keyout", HERE / "work/key.pem", "-out", HERE / "work/ca.pem"], check=True, stderr=subprocess.DEVNULL)


def add(name, secret):
    macros = {"{$CPANEL.HOST}": "host.docker.internal", "{$CPANEL.USER}": "demo", "{$CPANEL.DOMAIN.NOT_MATCHES}": "^dev[.]"}
    macros = [{"macro": key, "value": value} for key, value in macros.items()] + [{"macro": "{$CPANEL.TOKEN}", "value": secret, "type": 1}]
    template = zabbix("template.get", filter={"host": TEMPLATE}, output=["templateid"])
    return zabbix("host.create", host=name, groups=[{"groupid": group}], templates=template, macros=macros)["hostids"][0]


def values(host):
    return {item["key_"]: item["lastvalue"] for item in zabbix("item.get", hostids=host, output=["key_", "lastvalue", "lastclock"]) if item["lastclock"] != "0"}


def ask_again(host):
    """The button "Execute now" on the four questions."""
    masters = zabbix("item.get", hostids=host, search={"key_": ".get"}, output=["itemid"])
    return zabbix("task.create", [{"type": 6, "request": {"itemid": item["itemid"]}} for item in masters])


def problems(host):
    return sorted(problem["name"] for problem in zabbix("problem.get", hostids=host, output=["name"]))


if sys.argv[1:] == ["certificate"]:
    (HERE / "work").mkdir(exist_ok=True)
    certificate()
    sys.exit()

data = standin.CPanel.data = standin.quiet()
data["SSL/installed_hosts"].append(standin.certificate("dev.example.com", 900, 1))
threading.Thread(target=standin.serve("0.0.0.0", 2083, str(HERE / "work/ca.pem"), str(HERE / "work/key.pem")).serve_forever, daemon=True).start()
print("Zabbix", until("Zabbix", lambda: zabbix("apiinfo.version")))
token = until("the first sign-in", lambda: zabbix("user.login", username="Admin", password="zabbix"))

rules = {kind: {"createMissing": True, "updateExisting": True} for kind in ("template_groups", "templates", "items", "triggers", "discoveryRules", "valueMaps")}
for _ in range(2):  # an update must work too
    zabbix("configuration.import", format="yaml", rules=rules, source=YAML.read_text(encoding="utf-8"))
group = zabbix("hostgroup.create", name="Hosting")["groupids"][0]
shop, refused = add("shop", "TESTTOKEN"), add("refused", "WRONG")

until("the domains and mailboxes", lambda: "cpanel.certificate.end[example.com]" in [item["key_"] for item in zabbix("item.get", hostids=shop, output=["key_"])])
time.sleep(15)  # the server reads new settings every ten seconds
ask_again(shop)
until("a certificate's date", lambda: "cpanel.certificate.end[example.com]" in values(shop) and "cpanel.mailbox.percent[info@example.com]" in values(shop))
got = values(shop)
print(json.dumps(got, indent=1, sort_keys=True))
want = {
    "cpanel.error": "", "cpanel.disk.used": str(5 * standin.GB), "cpanel.disk.limit": str(20 * standin.GB), "cpanel.disk.percent": "25", "cpanel.files.used": "12535",
    "cpanel.files.percent": "3.1", "cpanel.bandwidth.percent": "10", "cpanel.mailboxes.count": "2",
    "cpanel.mailbox.used[info@example.com]": "104857600", "cpanel.mailbox.percent[info@example.com]": "9.8", "cpanel.mailbox.used[sales@example.com]": "5000",
    "cpanel.certificate.self_signed[example.com]": "0",
}
for key, value in want.items():
    assert got.get(key) == value, "%s is %r, want %r" % (key, got.get(key), value)
assert "cpanel.mailbox.percent[sales@example.com]" not in got, "a mailbox without a quota has no percentage"
assert not [key for key in got if "dev.example.com" in key], "a domain that was left out is watched"
assert problems(shop) == [], problems(shop)
unsupported = [item for item in zabbix("item.get", hostids=shop, filter={"state": 1}, output=["key_", "error"])]
assert not unsupported, unsupported

assert until("the refused token", lambda: problems(refused)) == ["cPanel: The API does not answer as it should"]
print("Refused:", values(refused)["cpanel.error"])

data["ResourceUsage/get_usages"][0]["usage"] = 19 * standin.GB
data["Quota/get_quota_info"]["inodes_used"] = 340000
data["Email/list_pops_with_disk"][0]["_diskused"] = 1073741000
data["SSL/installed_hosts"][:] = [standin.certificate("example.com", 2), standin.certificate("shop.example.com", 900, 1), standin.certificate("dev.example.com", 1)]
ask_again(shop)
full = [
    "cPanel: Certificate of example.com ends in less than 3 days", "cPanel: Disk space used: 95 %", "cPanel: Files used: 85 %",
    "cPanel: Mailbox info@example.com almost full", "cPanel: shop.example.com has a certificate browsers warn about",
]
# A date that jumps from sixty days to two may raise the smaller problem a moment before the larger one that hides it.
earlier = {"cPanel: Certificate of example.com ends in less than 10 days", "cPanel: Disk space used: 95 %"}
until("the problems", lambda: set(full) <= set(problems(shop)))
time.sleep(10)
print("Problems:", problems(shop))
assert set(problems(shop)) <= set(full) | earlier, problems(shop)

standin.CPanel.data = standin.quiet()
ask_again(shop)
until("the recovery", lambda: problems(shop) == [])
print("All good.")
