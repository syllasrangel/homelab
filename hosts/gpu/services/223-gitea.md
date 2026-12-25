# CT 223 · Gitea

Gitea 28.5.0 runs as the dedicated system user `git` on an unprivileged Debian 13 CT with 2 vCPUs, 2 GiB RAM and a 16 GiB disk.

| Purpose | Endpoint or path |
| --- | --- |
| Web | `http://192.168.2.223:3000` |
| Git over SSH | `ssh://git@192.168.2.223:2222` |
| Service | `gitea.service` |
| Protected configuration | `/etc/gitea/app.ini` |
| SQLite and application data | `/var/lib/gitea/data/` |
| Git repositories | `/var/lib/gitea/repositories/` |

Public registration is disabled and repositories default to private. The bootstrap admin is `syllasrangel`. Its initial password is stored in the CT's root-only `/root/gitea-admin-bootstrap.txt`, with a password change required on first login. The deployment uses the upstream binary verified against the Gitea release key. [Installation notes](https://docs.gitea.com/installation/install-from-binary/)
