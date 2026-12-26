# Deploying to Amazon Lightsail

This puts the app on one small server with HTTPS, so it can be installed on a phone.
Allow about an hour, plus any wait for your new domain to start working.

**Cost:** $7 a month for the server, about $15 a year for a `.com` domain, and a little for
backups ($0.05 per GB a month). Check the [current prices](https://aws.amazon.com/lightsail/pricing);
the console shows the domain price before you pay.

**What you get:** three containers, defined in `compose.yaml`:

| Container | Job |
|---|---|
| `app` | The API and web app. Saved readings live in a Docker volume on the server's disk. |
| `caddy` | Gets and renews a free HTTPS certificate and forwards requests to the app. |
| `daily-check` | Asks the app to fetch the town's page once a day, so each week is saved. Retries hourly after a problem. |

Commands in this guide are typed into the **server's** terminal (step 6), not on your PC,
except where it says otherwise.

## 1. Protect your AWS account

1. In the AWS console, turn on multi-factor authentication for the root user (**account menu > Security credentials**).
2. Open **Billing and Cost Management > Budgets** and create a monthly cost budget, for example $15, with an email alert.

## 2. Create the server

1. Open the [Lightsail console](https://lightsail.aws.amazon.com/) and choose **Instances > Create instance**.
2. Region: **N. Virginia (us-east-1)**, which is close to Massachusetts.
3. Platform **Linux/Unix**, then **Operating System (OS) only > Ubuntu 24.04 LTS**.
4. Network type: **Dual-stack** (needed for a static IPv4 address).
5. Plan: **$7** (1 GB memory, 40 GB disk).
6. Name it `rockport-water` and choose **Create instance**.

## 3. Give it a fixed address

1. In the left menu choose **Networking > Create static IP**.
2. Choose the same region, attach it to `rockport-water`, name it and choose **Create**.
3. Write down the address. The rest of this guide calls it `YOUR_IP`.

## 4. Set the firewall

Open the instance, then its **Networking** tab. Under **IPv4 Firewall**:

1. Choose **Add rule**, pick **HTTPS**, and choose **Create**.
2. Make sure there is also an **HTTP** rule. It is needed for the certificate and redirects visitors to HTTPS.
3. Edit the **SSH** rule: select **Restrict to IP address**, enter your home address
   (search "what is my IP" on your PC), and select **Allow Lightsail browser SSH**.

Under **IPv6 Firewall**, delete the SSH rule. You won't be connecting that way.

## 5. Get a domain and point it at the server

1. In the Lightsail console choose **Domains & DNS > Register domain**, pick a name, and follow the
   prompts. Leave privacy protection on, and decide whether you want automatic renewal.
2. If AWS emails you to verify your contact address, do it. An unverified domain gets suspended.
3. Registration can take a while. When it finishes, Lightsail has made a **DNS zone** for the domain.
4. Open that zone, choose **DNS records**, add an **Address (A) record** with record name `@`, resolving to your static IP, and save.
5. Check it from your PC, in PowerShell: `nslookup yourdomain.com`. Continue once it shows `YOUR_IP`.

## 6. Connect and install Docker

On the instance page choose **Connect using SSH**. A terminal opens in your browser.
Paste each block in turn (these follow [Docker's instructions for Ubuntu](https://docs.docker.com/engine/install/ubuntu/)).

```bash
sudo apt update
sudo apt install -y ca-certificates curl git
sudo install -m 0755 -d /etc/apt/keyrings
sudo curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
sudo chmod a+r /etc/apt/keyrings/docker.asc
```

```bash
sudo tee /etc/apt/sources.list.d/docker.sources <<EOF
Types: deb
URIs: https://download.docker.com/linux/ubuntu
Suites: $(. /etc/os-release && echo "${UBUNTU_CODENAME:-$VERSION_CODENAME}")
Components: stable
Architectures: $(dpkg --print-architecture)
Signed-By: /etc/apt/keyrings/docker.asc
EOF
```

```bash
sudo apt update
sudo apt install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
```

## 7. Start the app

```bash
git clone https://github.com/vw18t/rockport-ma-water-api.git
cd rockport-ma-water-api/deploy
cp .env.example .env
nano .env
```

Change `example.com` to your domain (no `https://`), then save with **Ctrl+O**, **Enter**, and leave with **Ctrl+X**.

```bash
sudo docker compose up -d --build
```

The first run takes a few minutes.

## 8. Check that it works

```bash
sudo docker compose ps
sudo docker compose logs daily-check
```

- All three containers should be **Up**, and `app` should say **healthy**.
- The log should say `Fetched reading for (...)`.
- Open `https://yourdomain.com` on your PC. You should see the water levels and no certificate warning.

Then install it on your phone:

- **iPhone:** open the address in Safari, then **Share > Add to Home Screen**.
- **Android:** open it in Chrome, then **menu > Install app** (or **Add to Home screen**).

## 9. Turn on backups

On the instance page open the **Snapshots** tab and enable **Automatic snapshots**.
Lightsail keeps the latest seven daily copies of the server, including your saved readings.
They are deleted if you delete the instance.

## Looking after it

All commands are run from `rockport-ma-water-api/deploy` on the server.

**Get a new version of the app** after changes are merged:

```bash
git pull
sudo docker compose up -d --build
```

**Monthly, update Caddy, Python and the server itself:**

```bash
sudo apt update && sudo apt upgrade -y
sudo docker compose pull caddy
sudo docker compose build --pull
sudo docker compose up -d
```

If `/var/run/reboot-required` exists afterwards, run `sudo reboot`. The app starts again by itself.

**Copy the saved readings** to a file:

```bash
sudo docker compose cp app:/app/data/readings.db ./readings-backup.db
```

`sudo docker compose down` stops the app and keeps the data.
**Adding `-v` deletes the saved readings and certificates.**

## If something is wrong

| What you see | What to check |
|---|---|
| The page doesn't load | Step 4's HTTP and HTTPS rules, and that `nslookup` shows `YOUR_IP`. |
| Certificate warning | `sudo docker compose logs caddy`. Usually the DNS record isn't working yet or `.env` has a typo. After fixing it, run `sudo docker compose up -d`. |
| `daily-check` reports a failure or a town page problem | `sudo docker compose logs app`, then `curl -I https://rockportma.gov/294/Water-System-Information`. The town's site could refuse requests from cloud servers, which can only be tested from the server itself. |
| Browser SSH won't connect | The **Allow Lightsail browser SSH** box in step 4. |

To stop paying: delete the instance, the static IP and any manual snapshots, and turn off the domain's automatic renewal.
