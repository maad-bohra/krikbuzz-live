# Deploying Krikbuzz Live

1. **Neon (database).** Create a project and copy the connection string. Keep `?sslmode=require` on the end.
2. **Upstash (Redis).** Create a database and copy the `rediss://...` URL. Check the free plan's daily command limit:
   the simulator uses roughly 90,000 Redis commands a day at one ball every 3 seconds.
3. **Render (API + simulator).** Push the project to GitHub, then New > Blueprint and pick the repo. Fill in
   `DATABASE_URL`, `REDIS_URL`, `GROQ_API_KEY` (can be empty) and `FRONTEND_URL` (set it after step 4).
   Open `https://<your-service>.onrender.com/api/health/ready`: both `database` and `redis` must say `ok`.
   Migrations run automatically on start (`alembic upgrade head`), and never drop tables.
4. **Vercel (frontend).** Import the repo, root directory `frontend`, framework Vite. Environment variables:
   `VITE_API_URL=https://<your-service>.onrender.com/api` and `VITE_WS_URL=wss://<your-service>.onrender.com`.
   Then put the Vercel URL into `FRONTEND_URL` on Render and redeploy the API (CORS only allows that origin).
5. **First admin.** Register on the live site, then run `python -m app.make_admin you@example.com` locally
   with `DATABASE_URL` pointing at Neon (or use the Render shell).
6. **Load test.** `python loadtest/ws_load_test.py --url wss://<your-service>.onrender.com/ws/matches/demo --clients 50 --duration 120`

If the build fails on Python, add the environment variable `PYTHON_VERSION` on Render (for example `3.13.5`).

## Free hosting setup (no paid plan)
- `render.yaml` uses Render's **free** plan, and `SINGLE_INSTANCE=true` makes the app run the simulator and the live feed in one process, so almost no Upstash commands are used.
- A free Render service sleeps after 15 minutes without traffic, which would stop the match. Add a free uptime monitor
  (for example UptimeRobot, or cron-job.org) that opens `https://<your-service>.onrender.com/api/health` every 5 minutes.
  One free service running all month fits inside Render's 750 free hours. Render may also restart a free service at any
  time; the match then carries on from the database. Check Render's current terms and limits before relying on this.
- Free instances are small, so run the load test on your live link and read the latency numbers before the demo.
- To go always-on later, change `plan: free` to `plan: starter` and remove the monitor.

## Demo accounts for judges
Run once against your live database (the value stays in that terminal window only):
```powershell
cd backend
$env:DATABASE_URL = "<your Neon connection string>"
python -m app.seed_demo_users
Remove-Item Env:DATABASE_URL
```
This creates `demo_fan` and `demo_admin`, with the passwords listed in the README. Use passwords you use nowhere else, and change them in `app/seed_demo_users.py` if you prefer.
