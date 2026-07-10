# FootyAgent

FootyAgent is a hackathon demo for organising amateur football matches with a visible multi-agent workflow.

The app starts from a natural-language organiser goal, asks for missing information, coordinates mock player and venue chats, sends reminders, selects a venue, builds balanced teams, and sends final confirmation messages to participating players.

## What Is In This Repo

- `frontend/` - single-page demo UI with chat threads, player/venue dialogs, game status, and monitoring tabs.
- `backend/` - Python 3.12 HTTP API, agent workflow, mock data, Bedrock integration, and tests.
- `docker-compose.yml` - local app on port `8000`, plus optional AgentCore-shaped service on port `8080`.
- `docs/aws-builder.md` - AWS Builder and AgentCore deployment notes.

## Requirements

- Docker Desktop
- AWS Bedrock model access for the configured model
- AWS credentials with permission to invoke Bedrock models

The app uses `strands-agents` and Bedrock from inside Docker. You do not need to install Python packages locally unless you want to run local tests outside Docker.

## Environment Setup

Create `.env` from the example:

```bash
cp .env.example .env
```

Edit `.env`:

```env
FOOTY_AGENT_RUNTIME=strands
FOOTY_AGENT_GOAL_EXTRACTOR=auto
AWS_ACCESS_KEY_ID=your_access_key_id
AWS_SECRET_ACCESS_KEY=your_secret_access_key
AWS_REGION=eu-central-1
FOOTY_AGENT_MODEL_ID=eu.amazon.nova-lite-v1:0
```

`AWS_SESSION_TOKEN` is only needed for temporary credentials from STS, SSO, or an assumed role. If you created a normal IAM access key, leave it unset.

To use Anthropic Claude Haiku in Bedrock, first enable model access in the AWS console, then set `FOOTY_AGENT_MODEL_ID` to the Bedrock model id you enabled in your region.

## Run With Docker

Build and start the app:

```bash
docker compose up -d --build footyagent
```

Open:

[http://127.0.0.1:8000](http://127.0.0.1:8000)

Check status:

```bash
docker compose ps footyagent
```

Watch logs:

```bash
docker compose logs -f footyagent
```

Stop:

```bash
docker compose down
```

## How To Use The Demo

1. Open the app at `http://127.0.0.1:8000`.
2. Click the `FootyAgent` thread.
3. Type a goal in the organiser chat, for example:

```text
Organize a football match next Friday after 21.
Flexible format: 5v5, 6v6, or 7v7.
Invite players from the Thursday Regulars group.
Prefer indoor if weather is bad, otherwise outdoor is fine.
Keep teams balanced.
Budget is around EUR 8 per player.
```

4. Click `Send`.
5. If FootyAgent asks for missing information, answer inside the organiser dialog.
6. Open player threads and answer on behalf of players.
7. Open venue threads and answer on behalf of venues.
8. Use the `Monitoring` panel to inspect:
   - timeline
   - logs
   - Bedrock requests and responses
   - final result
9. When the match is confirmed, participating player threads receive final messages with:
   - venue
   - time
   - format
   - price
   - team assignment
   - teammates

## Useful Demo Inputs

Player reply examples:

```text
Yes, I can play after 21:00.
```

```text
Yes, and I can bring one friend.
```

```text
No, I am injured.
```

Venue reply examples:

```text
Indoor 6v6 available at 22:00 for EUR 8 per player.
```

```text
We can offer 21:30 for EUR 120 total.
```

```text
No slots after 21:00.
```

## Reminder Agent

When the app is waiting for player replies, the Reminder Agent checks pending player threads every 2 minutes.

You can also click `Check reminders` in the player thread group. Manual reminders reset the timer, so the next automatic reminder waits for a fresh full interval.

## Game Status

The top `Game Status` widget shows the live planning state:

- status
- format
- confirmed player count
- venue
- price
- poll status

This is the fastest place to see where the match workflow currently is.

## Run Tests

Inside Docker:

```bash
docker compose build footyagent
docker compose run --rm footyagent python -m unittest discover -s backend/tests
```

Locally, if dependencies are installed:

```bash
python3 -m unittest discover -s backend/tests
```

Some tests can be skipped when Bedrock credentials are not configured. That is expected for local/offline runs.

## API Smoke Tests

Health:

```bash
curl http://127.0.0.1:8000/ping
```

Start a match:

```bash
curl -X POST http://127.0.0.1:8000/api/matches/start \
  -H "Content-Type: application/json" \
  -d '{"goal":"Organize a football match next Friday after 21. Flexible 5v5, 6v6 or 7v7. Budget EUR 8 per player."}'
```

Get state:

```bash
curl http://127.0.0.1:8000/api/matches/match-001
```

Send a player reply:

```bash
curl -X POST http://127.0.0.1:8000/api/matches/match-001/player-replies \
  -H "Content-Type: application/json" \
  -d '{"id":"player-001","reply":"Yes, I can play after 21:00."}'
```

Send a venue reply:

```bash
curl -X POST http://127.0.0.1:8000/api/matches/match-001/venue-replies \
  -H "Content-Type: application/json" \
  -d '{"id":"venue-001","reply":"Indoor 6v6 available at 22:00 for EUR 8 per player."}'
```

Trigger reminders:

```bash
curl -X POST http://127.0.0.1:8000/api/matches/match-001/reminders \
  -H "Content-Type: application/json" \
  -d '{}'
```

## API Endpoints

- `GET /ping` - health check and Strands availability.
- `GET /api/players` - mock player data.
- `GET /api/venues` - mock venue data.
- `POST /api/matches/start` - start a match from a user goal.
- `GET /api/matches/{id}` - read match state.
- `GET /api/matches/{id}/events` - read activity events.
- `POST /api/matches/{id}/clarify` - answer missing organiser info.
- `POST /api/matches/{id}/player-replies` - answer as a player.
- `POST /api/matches/{id}/venue-replies` - answer as a venue.
- `POST /api/matches/{id}/choose-venue` - choose from proposed venue candidates.
- `POST /api/matches/{id}/reminders` - manually invoke Reminder Agent.
- `POST /api/matches/{id}/finalize` - force-confirm a match.
- `POST /invocations` - AgentCore-shaped invocation endpoint.

## Agent Flow

```mermaid
flowchart TD
    UI["Chat UI"] --> API["Python API"]
    API --> O["Orchestrator Agent"]
    O --> P["Player Agent"]
    O --> C["Communication Agent"]
    O --> V["Venue Agent"]
    O --> T["Team Builder Agent"]
    O --> R["Rules Agent"]
    O --> M["Reminder Agent"]
    P --> PD["Mock players"]
    V --> VD["Mock venues"]
    C --> BR["Bedrock reply parsing"]
    T --> BT["Balanced teams"]
    R --> RV["Validation checks"]
    API --> UI
```

## AWS Bedrock Notes

The app uses Bedrock through Strands for:

- parsing organiser goals
- interpreting player replies
- interpreting venue replies
- guest follow-up details
- Bedrock request/response monitoring in the UI

Make sure your AWS account has model access enabled in the same region as `AWS_REGION`.

Common model values:

```env
FOOTY_AGENT_MODEL_ID=eu.amazon.nova-lite-v1:0
```

For Anthropic Claude Haiku, use the exact Bedrock model id shown in the AWS console for your selected region.

## AgentCore-Shaped Runtime

Start the AgentCore-shaped container:

```bash
docker compose --profile agentcore up -d --build footyagent-agentcore
```

Health:

```bash
curl http://127.0.0.1:8080/ping
```

Invoke:

```bash
curl -X POST http://127.0.0.1:8080/invocations \
  -H "Content-Type: application/json" \
  -d '{"input":{"prompt":"Organize a football match this Friday after 19:00 with balanced teams."}}'
```

More AWS deployment notes are in `docs/aws-builder.md`.

## Troubleshooting

If the app says Bedrock credentials are missing:

- verify `.env` exists
- verify `AWS_ACCESS_KEY_ID` and `AWS_SECRET_ACCESS_KEY` are set
- verify `AWS_REGION` matches the region where model access is enabled
- rebuild the container after changing `.env`

```bash
docker compose up -d --build footyagent
```

If a model call fails:

- open the `Monitoring -> Bedrock` tab
- check the Docker logs

```bash
docker compose logs -f footyagent
```

If the browser appears stale after frontend changes:

```bash
docker compose up -d --build footyagent
```

then hard-refresh the browser.

## Development Notes

- The project is intentionally simple: Python stdlib server plus vanilla HTML/CSS/JS.
- Match state is in memory; restarting Docker clears sessions.
- External messages and venue bookings are simulated.
- Real-world deployment should require human approval before sending external messages or booking venues.
- For future agent work, scan the current project state first instead of relying on older assumptions.
