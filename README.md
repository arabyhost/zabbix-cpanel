# cPanel account by HTTP, a Zabbix template

[![Tests](https://github.com/arabyhost/zabbix-cpanel/actions/workflows/tests.yml/badge.svg)](https://github.com/arabyhost/zabbix-cpanel/actions/workflows/tests.yml)

Watches cPanel hosting accounts from [Zabbix](https://www.zabbix.com/): disk space, number of files, bandwidth, mailboxes, databases and the SSL certificate of every domain.

Zabbix asks cPanel's own API with an API token of the account. **No root, no WHM and no agent on the hosting server**, so it works with shared hosting from any company that runs cPanel.

For Zabbix 7.0 and later. Every change is tested on a real Zabbix 7.0, 7.4 and 8.0.

## Set up

1. **Import** [`template_cpanel_account_http.yaml`](https://raw.githubusercontent.com/arabyhost/zabbix-cpanel/main/template_cpanel_account_http.yaml) in *Data collection → Templates → Import*.
2. **Create a token** in cPanel under *Security → Manage API Tokens*. A token opens the whole account, so give it an expiry date. The template only reads.
3. **Create a host** for each hosting account. It needs no interface. Link the template *cPanel account by HTTP* and fill three macros:

| Macro | |
|---|---|
| `{$CPANEL.HOST}` | The name in the address of your cPanel, such as `server.example.com` |
| `{$CPANEL.USER}` | The cPanel username |
| `{$CPANEL.TOKEN}` | The token. Zabbix keeps it as a secret |

The first figures come within ten minutes, or at once with *Execute now* on the four items whose name starts with *Get*. Domains and mailboxes are found by themselves, and new ones appear with the next round.

The server's certificate is checked, so the token never goes to another server. Use the host name your company gave you and not an IP address.

## What it watches

| | Every | Triggers |
|---|---|---|
| Disk space: used, limit, share; databases | 10 minutes | High above 80%, almost at the limit above 90%, runs out within a week at the pace of the last three days |
| Files and folders (inodes) | hour | Above 80% and 90% of the plan's limit |
| Bandwidth of the month | 10 minutes | Above 80% and 90% |
| Every mailbox | hour | Above 90% of its quota |
| Certificate of every domain | 3 hours | Ends in less than 10 days, less than 3 days, or browsers warn about it |
| CPU, memory, processes, entry processes | 10 minutes | None. Only on servers with CloudLinux |
| The API itself | 10 minutes | The token was refused, or no data for 40 minutes |

A plan without a limit has no share in %, so its triggers stay quiet.

## More macros

| Macro | Default | |
|---|---|---|
| `{$CPANEL.PORT}` | `2083` | |
| `{$CPANEL.DISK.WARN}`, `{$CPANEL.DISK.CRIT}` | `80`, `90` | The same with `FILES` and `BANDWIDTH` |
| `{$CPANEL.MAILBOX.CRIT}` | `90` | |
| `{$CPANEL.SSL.WARN}`, `{$CPANEL.SSL.CRIT}` | `10`, `3` | Days before the certificate ends |
| `{$CPANEL.NODATA}` | `40m` | |
| `{$CPANEL.DOMAIN.MATCHES}`, `{$CPANEL.DOMAIN.NOT_MATCHES}` | `.*`, `CHANGE_IF_NEEDED` | Which domains to watch |
| `{$CPANEL.MAILBOX.MATCHES}`, `{$CPANEL.MAILBOX.NOT_MATCHES}` | `.*`, `CHANGE_IF_NEEDED` | Which mailboxes to watch |

## If it does not work

- **"cPanel did not accept the username or the API token"**: the token has expired, or it belongs to another account. Disable the host until you have a new one, because a server's firewall may take repeated refusals for an attack.
- **"The API token feature is off"** or no *Manage API Tokens* in cPanel: the hosting company switches it on for the plan. Ask them.
- **A certificate or connection error beside *Get usage***: use the host name of the server and not your own domain, and check that port 2083 is open from your Zabbix server.
- **One of the four items is not supported, and the others work**: the plan does not have that feature. The error says which one. Disable the item.

[What each number means, and what to do when it is too high](https://arabyhost.com/en/guides/monitor-cpanel-account/).

## The same for other tools

[check_cpanel](https://github.com/arabyhost/check_cpanel) for Checkmk, Icinga and Nagios · [cpanel_exporter](https://github.com/arabyhost/cpanel_exporter) for Prometheus and Grafana

Made by [ArabyHost](https://arabyhost.com/en/), an Arabic-first web host in Cairo. License: MIT.
