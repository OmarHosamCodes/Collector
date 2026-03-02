const pretty = (value) => JSON.stringify(value, null, 2);

async function postJSON(url, payload) {
  const response = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });

  const data = await response.json().catch(() => ({}));
  if (!response.ok || data.ok === false) {
    const message = data.error || `Request failed with HTTP ${response.status}`;
    throw new Error(message);
  }

  return data;
}

function setOutput(el, value, isError = false) {
  el.classList.toggle("error", isError);
  el.textContent = typeof value === "string" ? value : pretty(value);
}

function withLoading(form, task) {
  return async (event) => {
    event.preventDefault();
    const button = form.querySelector("button[type='submit']");
    const initialText = button.textContent;

    button.disabled = true;
    button.textContent = "Working...";
    try {
      await task();
    } finally {
      button.disabled = false;
      button.textContent = initialText;
    }
  };
}

const facebookForm = document.getElementById("facebook-form");
const facebookOutput = document.getElementById("facebook-output");
facebookForm.addEventListener(
  "submit",
  withLoading(facebookForm, async () => {
    const formData = new FormData(facebookForm);
    const payload = {
      page_name: formData.get("page_name"),
      pages: Number(formData.get("pages") || 3),
      include_comments: Boolean(formData.get("include_comments")),
    };

    try {
      setOutput(facebookOutput, "Running Facebook scraper...");
      const data = await postJSON("/api/facebook/posts", payload);
      const summary = {
        total_posts: data.count,
        posts_preview: (data.posts || []).slice(0, 6).map((post) => ({
          post_id: post.post_id,
          time: post.time,
          likes: post.likes,
          comments: post.comments,
          text: (post.text || "").slice(0, 220),
          comments_preview: post.comments_preview,
        })),
      };
      setOutput(facebookOutput, summary);
    } catch (error) {
      setOutput(facebookOutput, error.message, true);
    }
  })
);

const instagramForm = document.getElementById("instagram-form");
const instagramOutput = document.getElementById("instagram-output");
instagramForm.addEventListener(
  "submit",
  withLoading(instagramForm, async () => {
    const formData = new FormData(instagramForm);
    const payload = {
      reel_url: formData.get("reel_url"),
      rps: Number(formData.get("rps") || 4),
      username: formData.get("username") || null,
      password: formData.get("password") || null,
    };

    try {
      setOutput(instagramOutput, "Running Instagram scraper...");
      const data = await postJSON("/api/instagram/comments", payload);
      const summary = {
        shortcode: data.shortcode,
        fetched_comments: data.count,
        pages_fetched: data.pages_fetched,
        exports: data.exports,
        comments_preview: (data.comments || []).slice(0, 20),
      };
      setOutput(instagramOutput, summary);
    } catch (error) {
      setOutput(instagramOutput, error.message, true);
    }
  })
);

const tiktokForm = document.getElementById("tiktok-form");
const tiktokOutput = document.getElementById("tiktok-output");
tiktokForm.addEventListener(
  "submit",
  withLoading(tiktokForm, async () => {
    const formData = new FormData(tiktokForm);
    const payload = {
      post_url: formData.get("post_url"),
      max_comments: Number(formData.get("max_comments") || 200),
    };

    try {
      setOutput(tiktokOutput, "Running TikTok scraper...");
      const data = await postJSON("/api/tiktok/comments", payload);
      const summary = {
        total_comments: data.count,
        comments_preview: (data.comments || []).slice(0, 30),
      };
      setOutput(tiktokOutput, summary);
    } catch (error) {
      setOutput(tiktokOutput, error.message, true);
    }
  })
);

const youtubeOutput = document.getElementById("youtube-output");

const youtubeSentimentForm = document.getElementById("youtube-sentiment-form");
youtubeSentimentForm.addEventListener(
  "submit",
  withLoading(youtubeSentimentForm, async () => {
    const formData = new FormData(youtubeSentimentForm);
    const payload = {
      video_url: formData.get("video_url"),
      max_comments: Number(formData.get("max_comments") || 300),
    };

    try {
      setOutput(youtubeOutput, "Running YouTube sentiment analysis (first run may download model)...");
      const data = await postJSON("/api/youtube/sentiment", payload);
      const summary = {
        total_comments: data.total_comments,
        categories: data.categories,
        counts: data.counts,
        comments_preview: (data.comments_with_emotions || []).slice(0, 20),
      };
      setOutput(youtubeOutput, summary);
    } catch (error) {
      setOutput(youtubeOutput, error.message, true);
    }
  })
);

const youtubeHateForm = document.getElementById("youtube-hate-form");
youtubeHateForm.addEventListener(
  "submit",
  withLoading(youtubeHateForm, async () => {
    const formData = new FormData(youtubeHateForm);
    const payload = {
      video_url: formData.get("video_url"),
      max_comments: Number(formData.get("max_comments") || 300),
    };

    try {
      setOutput(youtubeOutput, "Running YouTube hate-speech analysis (first run may download model)...");
      const data = await postJSON("/api/youtube/hate-speech", payload);
      const summary = {
        total_comments: data.total_comments,
        categories: data.categories,
        counts: data.counts,
        top_abusive_comments: (data.sorted_comments || []).slice(0, 20),
      };
      setOutput(youtubeOutput, summary);
    } catch (error) {
      setOutput(youtubeOutput, error.message, true);
    }
  })
);
