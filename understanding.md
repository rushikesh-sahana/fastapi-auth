# Understanding the AI-native SDLC diagram

## The main idea

This picture is a **map for adopting practices**, not a picture of the exact order one feature moves through software development.

- The **orange boxes** are starting points. You can adopt any one of them first because no arrow points into them.
- The **black boxes** are practices that become easier or more useful after some earlier practices are in place.
- An **arrow into a box** means: adopt the box it comes from first, because it is a prerequisite or gives useful context.
- The numbers down the left suggest adoption waves. They are not a required sequence for every team, and the arrows matter more than the row positions.

For a real feature, the familiar work still happens: capture the need, design it, build and test it, review and deploy it, then learn from production. The diagram shows how to build the AI-supported practices and guardrails that help those stages work together.

## Example: customers need to see their order status

Imagine customers keep contacting support to ask where their online orders are. The team wants to add an order-status page.

### Start with an orange box

The team could begin with **Capture intent**. A support person explains the problem in everyday language. AI helps write an `intent.md` describing:

- the problem: customers cannot easily find their order status;
- the desired result: signed-in customers can see status and an estimated delivery date;
- a constraint: customers must only see their own orders.

A product owner reviews and accepts the intent. That gives design and engineering a clear starting point.

The team could instead first set up `CLAUDE.md`, **Feedback loop**, **Hooks**, or **Plan mode**. Those are also orange starting points. They improve different parts of the development process, and the team can add the others over time.

### What is `CLAUDE.md`?

`CLAUDE.md` is a short instruction file in a code repository. It tells Claude Code how this project works and what rules to follow.

For the order-status feature, it could say:

```md
- Run tests with `pytest`.
- Customer API routes must require login.
- Check that an order belongs to the customer before showing its status.
```

Claude Code reads these instructions while working in the project.

### Add the practices the arrows lead to

Here is a quick example of each practice for the order-status feature:

| Practice | What the team does |
| --- | --- |
| **Capture intent** | Write down that customers need to see their order status. |
| **CLAUDE.md** | Tell Claude Code how to run tests and follow the project's login rules. |
| **Feedback loop** | When the AI makes a mistake, add the useful correction to the project's instructions or checks. |
| **Hooks** | Automatically block a change that exposes an order without checking who owns it. |
| **Plan mode** | Ask AI to list the files and tests it plans to change; an engineer approves the plan first. |
| **Skills** | Give AI the team's reusable security rules for customer APIs. |
| **Requirements & design** | Decide what the page shows and how customers access it. |
| **Subagents** | Have one AI agent inspect the API and another check the page, then review both results. |
| **Evals** | Check that a customer sees their own order but cannot see another customer's order. |
| **PR review** | Review the code and test results before merging. |
| **CI/CD** | Automatically run checks and deploy the approved change. |
| **Closing the loop** | Watch for errors and customer feedback; use what the team learns to define the next improvement. |

## How to read the arrows in this example

Suppose the diagram has an arrow from **Evals** to **PR review**. Read it as: setting up evaluations first gives the review process useful automated evidence. It does not mean that every individual feature must literally pass through a box called “Evals” before anyone can review it.

Likewise, an arrow from **PR review** to **CI/CD** means the team should establish a reliable review practice before automating more of the release path. The arrow is about adoption dependencies between practices.

The long arrow from **Capture intent** toward **Closing the loop** represents the connection between the original goal and what the team learns after release. Production feedback can become the next intent, so the work forms a loop instead of ending at deployment.

## In one sentence

Start with any orange practice, follow arrows to add the supporting practices, and use the resulting setup to move a feature from a clearly recorded need through reviewed, tested delivery and back to learning from production.
