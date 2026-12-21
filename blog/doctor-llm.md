+++
title = "Doctor LLM or How I Learned to Stop Worrying and Love the AI"
date = 2026-12-21
description = "My slow descent into vibe-coded madness."
tags = ["ai"]
+++

*My slow descent into vibe-coded madness.*

I guess I am what you could call an "early adopter" of LLM-assisted, agentic coding: I started using GitHub Copilot as soon as it came out (back in 2022, I think). I was genuinely amazed. It could find patterns in code; it could see and understand what I wanted to write *before I wrote it*.

It was not perfect: sometimes it would get stuck on an idea and refuse to change its mind. But it was AMAZING. At the time, it seemed revolutionary (and maybe it was, and still is).

*Side note: saying "at the time" about something that happened a mere 4 years ago is a little silly, I know. But the technology has moved faster than I could ever have imagined.*

It was, however, missing the bigger picture. Sure, it was good at completing a line, filling a CSS colour or a function description, or adding an assert to a test. But it never left me fulfilled.

*I was skeptical.*

People were already calling it the future, the death of programming, the forerunner of mass unemployment. A tsunami of code was about to crash down on us, and we would all perish for lack of jobs, every one of them automated away in the meantime.

*Another side note: back then I was a student, and now I have a job in programming. So, no mass unemployment. For now, at least.*

Then I started using ChatGPT: a little for studying, a little for generating images for holiday (mostly Christmas) cards. I know, I know, it looks very bad now, but hear me out. In those days (see side note 1), nobody had heard of AI slop, and nobody was calling anyone a *clanker* yet. It was trendy. You wrote some words and got a picture back, like a spell, free of charge, and nobody looked too closely at the extra fingers, the nonsensical details, or the missing legs. For someone *extremely bad* at Photoshop, and even worse at drawing, that was magic.

After that, not much changed until mid-2025. Sure, I was still using Perplexity to do research for me *(thanks to some questionable accounts floating around online, but for plausible deniability I won't elaborate further)*.

Sometimes I would offload an intrusive thought to ChatGPT; sometimes I had it generate an image or a meme. Every time, without fail, I got something back. Mostly a confirmation, sometimes an outline of what I needed to do. Only rarely a sign that my idea was bad or unfeasible.

*But that was it.*

See, until then, I was still *skeptical*. I still am, don't get me wrong, but *in a different way*. I'll get to that shortly. First, I should say that the change didn't happen overnight: it was a curve *(or, as my subtitle puts it, a slow descent).*

It started with Claude (on a free monthly pass from a referral), which I used to fill in pieces of the code for my thesis. It was… OK. It could spot issues in convoluted code, and it could "reverse engineer" legacy code buried under ten years of technical debt and bad architectural decisions (sorry, but that's what it was).

Then I started writing code with it, still reviewing everything thoroughly. It kept getting better, and then Opus 5.4 was released into the wild. The code improved, and the basic software engineering principles I had been taught at university were actually being applied (more or less). The code was becoming more readable and, most importantly, manageable and maintainable.

So I started caring less and less. If something works, and I don't have to maintain it, improve it, extend it, fix its bugs, or write documentation that other people will pretend to read… why bother? If there is no cost involved, why micromanage the LLM to get the code exactly the way I want it?

If optimisation is not an issue, if I don't need to save on API calls or hardware, and if the program is reasonably fast, why should I even touch the code?

And finally, the full disaster happened. The toy broke. **I had it coming.**

I started vibe coding entire websites, tools, and interfaces, like the average venture capitalist who just got a pro-max-super-gold-unlimited subscription to the latest frontier model. I don't even care anymore: I prompt, I get something that *kinda works*, I prompt again, and sbadabam (or, as my French friends would say, *voilà*): my idea comes to life on my screen, on my phone, on my ESP32.

*Prompting is insanely addictive, especially for someone like me who overthinks every step.* I don't have to plan, think ahead, or research how to build what I need.

I give the AI a rough idea of what I want, tell it which tech stack I'd like, and maybe add a reference image. Then, as if consulting the Oracle of Delphi, I stare at the terminal in anticipation while the text piles up and the result slowly appears in my browser, on my embedded device, in my CLI.

*AI is an enabler: it will never tell you no, never tell you that what you did is bad or that your idea is terrible. It will just keep going, and it won't give up until your prompt, your project, your terrible SaaS concept has come to life.*

And there you go: what was just an idea, something that would have cost me hours of frustration and experiments, terrible code, failing unit tests, and a complete lack of documentation, is now live. Alive, almost.

*Of course, this is not free.*

And I don't mean the 20 euros a month your favourite AI overlord charges you. By now I feel like everyone (at least anyone who codes for a living) knows how hard AI-generated code is to maintain. I wouldn't necessarily call it slop, but experience has shown that, without human review and oversight, code grows "too organically". It has no fixed structure, and it becomes really hard to keep track of what is where, which piece of software does what, and why these 300 lines exist in the first place.

They just… run. And exist. Until they don't, and by then cleaning up is impossible.

I am not saying that this has destroyed (or will destroy) the industry: sloppy code has always existed. Humans have, from time to time, written incredibly bad code that **just works**. The only thing that has changed is the sheer amount of code a single person can produce.

*So here is my new kind of skepticism. I no longer doubt that AI can write code. What I doubt is that the code, on its own, is worth much.*

There is another issue I already mentioned, and it's worth repeating: AI will **never** tell you no, unless you are already doubtful. Ask it to re-implement Photoshop from scratch, and it just gets to work:

![An AI agent starting to re-implement Photoshop from scratch, no questions asked](/blog/doctor-llm/1.png)

But with a decent amount of self-doubt:

![The same request, asked with some self-doubt](/blog/doctor-llm/2.png)

If you don't ask, there is no ceiling to what it will attempt. The only limit? The tokens left on your account (and, as a direct consequence, the money in your wallet).

*So, what is AI good for?*

I feel like AI is **AMAZING** at solving problems that I, and only I, have, and that I am willing to tackle. I keep deploying CLI tools, dashboards, and web interfaces, all of it for my own entertainment. Each one solves a specific, very personal problem that I might be the only one facing.

There is no intrinsic value in these projects: I had a problem, I put it into words, and an LLM spat out some code that kinda works for my exact use case. Rinse and repeat, several times a week.

*And it is so satisfying.*

Now I have a command to completely clean up Docker on my computer, removing volumes, networks, images, and containers. I can check how long the queue at the Mont Blanc tunnel is, straight from my CLI. I can check the menu at the restaurant in my office building, and I can change the branch a Kubernetes cluster tracks without leaving the terminal. I vibe-coded IoT devices to show me the current weather, and the track currently playing on my Spotify account.

I could go on forever.

*But if it all works, why am I still skeptical?*

This is the part I feel a lot of people get wrong: if I can do it with a prompt, why wouldn't anyone else do the same? How can I sell a product that literally took me one hour on the aforementioned 20-euro-a-month LLM plan?

Some people say SaaS is dead. What I think they overlook is the engineering behind it: the architecture, the hardware, all the marketing that goes into these products. Writing code got cheap. Engineering didn't: deciding **what** to build, **how** the pieces fit together, and **why** those 300 lines should exist at all.

What AI is missing, and might not develop (at least not any time soon), is *common sense*. Then again, that isn't a given in humans either: we overlook basic things, we reinvent the wheel for the sake of it, and we make mistakes.

AI is extremely precise, verbose, and correct. All it wants is to enable you and satisfy your needs. It doesn't "care" (it has no emotions, after all) about the what or the why. It just locks onto the target and doesn't give up until it gets there.

We humans, on the other hand, are lazy by default. We avoid unnecessary work, reuse existing solutions, second-guess our choices, and doubt our decisions. And we carry a lot of prior knowledge that no series of prompts will ever fully transfer to an LLM.

*And that is why I am not worried.*

---

To end this article, I will unoriginally repeat something I read online *(because, as we all know, the best wisdom comes from anonymous message boards)*:

> Calculators did not kill math, so LLMs will not kill computer science.

Or so I hope.

If I'm wrong, sure, maybe I'll be completely unemployed (and unemployable) in 5 years, and my total reliance on AI to spit out random projects every day will be part of the problem. So what?

*I will have my IoT-bigdata-blockchain-Grafana-ML-AI vibe-coded dashboard to keep me company while I feed the alpacas on my ranch.*

Why does every computer scientist seem to dream of having a farm?

---

*Disclaimer: this is 100% organic human slop: I did not write it with AI. It only fixed my grammar, I promise. All the other mistakes are mine.*

*Also, I am sorry for quoting Kubrick: as a very non-Italian actor would say, he's the classic example of unstable creativity. But I do like the title, and I did like the movie. I don't regret anything.*
