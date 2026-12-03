# Gemini Enterprise probe sheet

Fill in the **answer** column during the live probe. Keep the answer factual; note what you observed rather than what you expected.

| Question | answer | what to do if the answer is bad |
|---|---|---|
| **G1.** Can the project start the Plus trial and create a Gemini Enterprise app? |  | Ask the organisers about access and credits. If registration is blocked, use the labelled ADK Web fallback and ask whether it is acceptable. |
| **G2.** Where does the supervisor's identity arrive: a masked email, a placeholder, or nothing? |  | If there is no usable identity, the agent must refuse decisions. Use the web panel and report that the platform did not pass the supervisor identity. |
| **G3.** Does `user_content` contain only the latest message? Check its preview and length after a long chat. |  | If it contains earlier turns or assistant replies, typed confirmation is unsafe. Switch to platform confirmation only if its prompt works; otherwise use the web panel. |
| **G3b.** What are the `user_content_part_kinds`? |  | Record every part kind. If it is not just text, report what the platform supplied; do not treat unexpected content as the supervisor's typed confirmation. |
| **G4.** In platform mode only, does ADK's approval prompt show, hide, or hang? |  | If it hides or hangs, set `SAAKSHI_REQUIRE_CONFIRMATION=0` only if you choose that mode, keep demo data clean, and state that the prompt was unavailable. |
| **G5.** Can the deployed agent reach the Saakshi server and list the flagged sale? |  | Check the public HTTPS server URL, network access, and supervisor key. Use the web panel if the agent cannot reach the server. |
| **G6.** Can the agent call its model at the global endpoint? |  | Record the exact failure and check the model's endpoint and project access before the demo. Do not claim the live agent works if the call fails. |
| **G7.** Does an in-place redeploy avoid the daily creation-quota error 429? |  | Update the existing Agent Runtime resource with its engine id. Do not create another resource unless you have checked the quota and explicitly accept it. |
| **G8.** What is the first-message delay after 15 minutes idle? |  | Record the observed delay. If it is too long for the demo, keep the service warm only while recording and check the cost. |
| **G9.** What are the trial end date and seat price? |  | Ask the organisers or check the console. Set a reminder to end the trial before billing starts. |
