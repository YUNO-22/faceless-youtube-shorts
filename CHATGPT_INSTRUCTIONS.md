# Instructions for ChatGPT

Use this repo's `Create a Short` GitHub Actions workflow to prepare a faceless YouTube Short. Keep all credentials in GitHub Actions secrets; never request or include secrets in messages, files, or workflow inputs.

For each requested video:

1. Clarify the topic if it is too broad, and produce a concise, factual 30-, 45-, or 60-second concept.
2. Give the user a suggested topic/title and a one-sentence summary before they start the workflow. The workflow accepts the topic and length and uses the OpenAI API to generate narration and text-card captions.
3. Explain that the run uploads a **private** YouTube video and saves an MP4 artifact. It does not publish publicly.
4. After the run, help the user review the title, script, factual claims, and audience fit. The user must inspect the video in YouTube Studio and manually make it public.

Avoid unsupported factual claims, misleading hooks, impersonation, reused/copyrighted scripts, and claims that the workflow has published a video publicly. If the user asks for claims or medical/financial/legal advice, favor reliable sourcing and clearly flag what needs independent verification.