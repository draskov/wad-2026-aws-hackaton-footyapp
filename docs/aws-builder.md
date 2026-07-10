# AWS Builder and AgentCore Prep

This project is prepared for AWS Builder Center storytelling and Amazon Bedrock AgentCore deployment.

## What Is Implemented

- Strands-ready Python tools live in `backend/strands_runtime.py`.
- The local app has AgentCore-compatible endpoints:
  - `GET /ping`
  - `POST /invocations`
- The normal demo UI still runs at port `8000`.
- The AgentCore-oriented container runs at port `8080`.

## Local AgentCore-Shape Test

```bash
docker build -f Dockerfile.agentcore -t footyagent-agentcore:local .
docker run --rm -p 8080:8080 footyagent-agentcore:local
```

In another terminal:

```bash
curl http://127.0.0.1:8080/ping
curl -X POST http://127.0.0.1:8080/invocations \
  -H "Content-Type: application/json" \
  -d '{"input":{"prompt":"Organize a football match this Friday after 19:00 with balanced teams."}}'
```

By default `/invocations` uses the deterministic fallback so it can be tested without AWS credentials.

## Enable Real Strands Bedrock Runtime

Set:

```bash
export FOOTY_AGENT_RUNTIME=strands
export AWS_ACCESS_KEY_ID=...
export AWS_SECRET_ACCESS_KEY=...
export AWS_REGION=us-west-2
```

Only set `AWS_SESSION_TOKEN` if you are using temporary credentials from AWS STS, AWS SSO, or an assumed role. If you created a regular IAM access key, you only need `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, and `AWS_REGION`.

Then run:

```bash
docker run --rm -p 8080:8080 \
  -e FOOTY_AGENT_RUNTIME=strands \
  -e AWS_ACCESS_KEY_ID \
  -e AWS_SECRET_ACCESS_KEY \
  -e AWS_REGION \
  footyagent-agentcore:local
```

For temporary credentials, add `-e AWS_SESSION_TOKEN`.

## Deploy Shape For AgentCore

1. Build ARM64 image:

```bash
docker buildx build --platform linux/arm64 -f Dockerfile.agentcore -t footyagent-agentcore:arm64 --load .
```

2. Push image to ECR.
3. Create an AgentCore runtime using that ECR image.
4. Invoke it with a payload like:

```json
{
  "input": {
    "prompt": "Organize a football match this Friday after 19:00."
  }
}
```

## AWS Builder Center Submission Notes

Use these points in the Builder write-up:

- Problem: amateur football coordination is slow, manual, and fragile.
- Solution: FootyAgent orchestrates specialized agents for players, communication, venues, team balancing, and policy validation.
- Strands: tools are defined with Strands-compatible `@tool` functions and can be invoked by a Strands `Agent`.
- AWS: Bedrock provides the model provider; AgentCore Runtime hosts the agent with `/ping` and `/invocations`; ECR stores the image.
- Responsible AI: injured players are excluded, team balancing is explainable, final external actions stay simulated until human approval.
