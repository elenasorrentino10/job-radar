# No-code guide

For people who don't program. You will edit one text file (your profile) and click around in n8n. No code.

## 1. Start it

You need [Docker Desktop](https://www.docker.com/products/docker-desktop/). Then, in a terminal, inside the `job-radar` folder:

```bash
make up
```

No `make`? Run `docker compose up -d --build`, wait until `http://localhost:5678` opens, then run `docker compose exec n8n n8n import:workflow --separate --input=/workflows`.

Open `http://localhost:5678` and create the owner account. It lives only on your computer.

## 2. Write your profile

1. Copy `config/profile.example.toml` to `config/profile.toml`.
2. Open it in any text editor. Each line has a comment that explains it. The parts people change most:
   - `[titles] include`: words a job title must contain;
   - `[skills] weights`: your skills, and how much each one matters to you;
   - `[location] accept / reject`: where you can work from;
   - `[seniority] max_years`: postings asking for more years are dropped;
   - `[weights]`: what counts most for you. Skills first? Location first?
3. In the `.env` file (copy it from `.env.example`), add `JOB_RADAR_PROFILE=/app/config/profile.toml`.
4. Restart: `docker compose up -d`.

Not sure about the weights? Run the workflow, read the digest, change one number, run it again. Every posting shows why it scored as it did.

## 3. Run it once

In n8n, open **job-radar · daily digest** and click **Execute workflow**. Each node turns green and shows how many items passed through. Then open `http://localhost:8000` to read the digest.

A second run on the same day shows fewer postings: the ones already sent aren't sent again.

## 4. Get the digest by email or Slack (optional)

**Email:**
1. In `.env`, set `DIGEST_EMAIL_TO=` followed by your address.
2. In n8n, open the **Send digest by email** node and create an SMTP credential (your email provider's SMTP settings; for Gmail you need an app password).
3. Restart with `docker compose up -d`.

**Slack:**
1. Create an incoming webhook in your Slack workspace (Slack: *Apps → Incoming Webhooks*).
2. In `.env`, set `SLACK_WEBHOOK_URL=` followed by the webhook URL. Keep it private: anyone with it can post to your channel.
3. Restart with `docker compose up -d`.

## 5. Make it daily

Click **Publish** (or the active switch) on the workflow. It runs every day at 08:00. To change the time, open **Every morning** and change the hour. Please don't run it more than 4 times a day: Remotive asks for that.

## 6. Change the sources

- **Another Remotive category:** in **Remotive API**, change `category` (for example `data`, `devops`, `product`, `customer-support`).
- **Another We Work Remotely feed:** in **We Work Remotely RSS**, paste one of the category feeds listed on [their RSS page](https://weworkremotely.com/remote-job-rss-feed).

Whatever you change, keep the links back to the boards in the digest: it's the condition for using their feeds.
