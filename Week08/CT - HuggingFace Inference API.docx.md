**Hugging Face Inference API**

**Table of Contents**

1. [Introduction to Hugging Face Inference API](#bookmark=id.d7o04gkxgy4p)

2. [Core Concepts and Architecture](#bookmark=id.rggh3um10msh)

3. [Getting Started: Setup and Authentication](#bookmark=id.71jj9aafuby5)

4. [API Usage Fundamentals](#bookmark=id.5cuqcqykb5v0)

5. [Finding the Right Models](#bookmark=id.v1aibat0dpx0)

6. [Understanding Pricing and Credits](#bookmark=id.e4joeoq9u0h8)

7. [Applications Examples](#bookmark=id.gf5fobbl9per)

8. [Useful Resources](#bookmark=id.46uefcmcrpol)

**1\. Introduction to Hugging Face Inference API {\#introduction}**

**What is Hugging Face Inference API?**

Hugging Face Inference API is a serverless solution that provides instant access to thousands of pre-trained machine learning models without infrastructure setup. Think of it as a bridge between your application and state-of-the-art AI models hosted in the cloud.

**Key Benefits**

**Simplicity**: Send HTTP requests, receive AI-powered results. No complex ML knowledge required.

**Cost-Effective**: Pay-as-you-go pricing, perfect for prototyping and small to medium applications.

**Diverse Models**: Access to hundreds of thousands of models for text, image, and audio processing.

**Production-Ready**: Robust infrastructure that scales from development to production.

**2\. Core Concepts and Architecture {\#concepts}**

**Inference Providers vs Inference Endpoints**

**Inference Providers**: Unified gateway to multiple serverless AI providers (Groq, Together AI, etc.) through a single API. Ideal for learning and moderate-scale applications.

**Inference Endpoints**: Dedicated infrastructure for specific models with guaranteed resources. Better for production with high-volume requirements.

**Architecture Flow**

`Your Application → HTTP Request → Hugging Face API → AI Provider → Model → Response`

**Supported Tasks**

* **Text Classification**: Sentiment analysis, topic detection

* **Text Generation**: Chatbots, content creation

* **Summarization**: Document and review summarization

* **Translation**: Multi-language support

* **Question Answering**: Document-based Q\&A

**3\. Getting Started: Setup and Authentication {\#setup}**

**Step 1: Create Account and Token**

1. Visit [huggingface.co](https://huggingface.co) and create an account

2. Go to Settings → Access Tokens

3. Create a new token with "Read" permissions

4. Store securely (never expose in client-side code)

**Step 2: Install Required Packages**

`pip install huggingface_hub requests python-dotenv`

**Step 3: Environment Setup**

Create a `.env` file:

`HF_TOKEN=hf_your_token_here`

**Step 4: Test Authentication**

`import os`  
`from dotenv import load_dotenv`  
`from huggingface_hub import InferenceClient`

`load_dotenv()`  
`client = InferenceClient(token=os.getenv("HF_TOKEN"))`

`# Test connection`  
`try:`  
    `result = client.text_classification("This is a test message")`  
    `print("✅ Authentication successful!")`  
`except Exception as e:`  
    `print(f"❌ Authentication failed: {e}")`

**4\. API Usage Fundamentals {\#usage}**

**Method 1: Using InferenceClient (Recommended)**

`from huggingface_hub import InferenceClient`  
`import os`

`client = InferenceClient(token=os.getenv("HF_TOKEN"))`

`# Simple sentiment analysis`  
`result = client.text_classification(`  
    `"I love this hotel! The staff was amazing.",`  
    `model="tabularisai/multilingual-sentiment-analysis"`  
`)`  
`print(result)`  
`# Output: [TextClassificationOutputElement(label='Very Positive', score=0.5396232604980469), TextClassificationOutputElement(label='Positive', score=0.3141801953315735), TextClassificationOutputElement(label='Neutral', score=0.09932753443717957), TextClassificationOutputElement(label='Negative', score=0.027335913851857185), TextClassificationOutputElement(label='Very Negative', score=0.01953311264514923)]`

**Method 2: Direct HTTP Requests**

`import requests`  
`import os`

`def query_api(payload, model_id):`  
    `API_URL = f"https://api-inference.huggingface.co/models/{model_id}"`  
    `headers = {"Authorization": f"Bearer {os.getenv('HF_TOKEN')}"}`  
    `response = requests.post(API_URL, headers=headers, json=payload)`  
    `return response.json()`

`# Usage`  
`result = query_api(`  
    `{"inputs": "I love this hotel!"},`  
    `"tabularisai/multilingual-sentiment-analysis"`  
`)`

**Understanding API Responses**

`# Sentiment Analysis Response`  
`[[{'label': 'Very Positive', 'score': 0.5731988549232483},`  
  `{'label': 'Positive', 'score': 0.3115868866443634},`  
  `{'label': 'Neutral', 'score': 0.07677650451660156},`  
  `{'label': 'Negative', 'score': 0.02130034752190113},`  
  `{'label': 'Very Negative', 'score': 0.017137445509433746}]]`

`# Text Generation Response`  
`[{'generated_text': 'Welcome to our luxury resort where...'}]`

`# Summarization Response`  
`SummarizationOutput(summary_text='The Eiffel Tower has become the tallest free-standing building in the world.')`

**Basic Error Handling**

`def safe_inference(client, text, model):`  
    `try:`  
        `return client.text_classification(text, model=model)`  
    `except Exception as e:`  
        `if "429" in str(e):  # Rate limit`  
            `print("Rate limit hit, waiting...")`  
            `time.sleep(2)`  
            `return safe_inference(client, text, model)`  
        `else:`  
            `return {"error": str(e)}`

**5\. Finding the Right Models {\#model-hub}**

**Browsing the Model Hub**

The Hugging Face Hub contains hundreds of thousands of models. Finding the right one for your travel application requires understanding the search and filtering system.

**Basic Model Search**

**Web Interface**: Visit [huggingface.co/models](https://huggingface.co/models) to browse models with visual filters.

**Programmatic Search**: Use the Hugging Face Hub library to search models programmatically:

`from huggingface_hub import HfApi`

`api = HfApi()`

`# List all models (returns iterator)`  
`models = api.list_models()`

`# Search with filters`  
`filtered_models = api.list_models(`  
    `filter=["text-classification", "pytorch"],`  
    `search="sentiment",`  
    `sort="downloads",`  
    `direction=-1,`  
    `limit=10`  
`)`

`for model in filtered_models:`  
    `print(f"Model: {model.id}")`  
    `print(f"Downloads: {model.downloads}")`  
    `print(f"Task: {getattr(model, 'pipeline_tag', 'Not specified')}")`  
    `print("---")`

**Advanced Filtering Options**

**By Task Type**:

`# Find sentiment analysis models`  
`sentiment_models = api.list_models(`  
    `filter="text-classification",`  
    `search="sentiment analysis",`  
    `limit=5`  
`)`

`# Find text generation models`  
`generation_models = api.list_models(`  
    `filter="text-generation",`   
    `search="chat conversational",`  
    `limit=5`  
`)`

`# Find summarization models`    
`summary_models = api.list_models(`  
    `filter="summarization",`  
    `limit=5`  
`)`

**By Language**:

`# Filter models by language`  
`models = api.list_models(`  
    `search="vietnamese OR vietnamese-language OR vi",`  
    `limit=10`  
`)`

**Popular Vietnamese NLP Models**

**PhoBERT** \- State-of-the-art Vietnamese BERT:

`# Vietnamese sentiment analysis`  
`vietnamese_sentiment = client.text_classification(`  
    `"Khách sạn này rất tuyệt vời! Nhân viên thân thiện.",`  
    `model="vinai/phobert-base"`  
`)`

**Vistral** \- Vietnamese conversational model:

`# Vietnamese chatbot`  
`vietnamese_chat = client.text_generation(`  
    `"Bạn có thể gợi ý cho tôi một số địa điểm du lịch ở Đà Nẵng không?",`  
    `model="Viet-Mistral/Vistral-7B-Chat"`  
`)`

**Vietnamese GPT-2**:

`# Vietnamese text generation`  
`vietnamese_text = client.text_generation(`  
    `"Du lịch Việt Nam là một trải nghiệm",`  
    `model="NlpHUST/gpt2-vietnamese"`  
`)`

**English-Vietnamese Translation**:

`# Translation for travel content`  
`translation = client.translation(`  
    `"The hotel service was excellent and the location was perfect.",`  
    `model="VietAI/envit5-translation"`  
`)`

**6\. Understanding Pricing and Credits {\#pricing}**

**Free Tier and Monthly Credits**

Hugging Face provides free monthly credits to get started with Inference Providers:

**Free Tier Limits**

**Free Account**:

* \$0.10 monthly credits for Inference Providers

* Subject to change, but sufficient for testing and learning

* No pay-as-you-go option when credits are exhausted

**PRO Account Benefits**

**PRO Account (\$9/month)**:

* \$2.00 monthly included credits (20x more than free)

* Pay-as-you-go option when credits are exhausted

* Higher rate limits for API requests

* Priority access to GPU resources

PRO tier can handle approximately:

* \~4,000 sentiment analysis requests

* \~1,000 text generation requests

* \~100 image generation requests  
  Plus pay-as-you-go for additional usage

**Pay-As-You-Go Pricing**

**Routed by Hugging Face**:

* Monthly credits apply automatically

* Single bill from Hugging Face

* No need for multiple provider accounts

* Pay-as-you-go after credits are exhausted (PRO only)

**7\. Applications Examples {\#examples}**

**Example 1: Sentiment Analysis for Travel Reviews**

**Basic Usage:**

`from huggingface_hub import InferenceClient`

`client = InferenceClient(token=os.getenv("HF_TOKEN"))`

`# Analyze single review`  
`review = "The hotel was absolutely amazing! Clean rooms, friendly staff, and great location."`  
`result = client.text_classification(`  
    `review,`  
    `model="tabularisai/multilingual-sentiment-analysis"`  
`)`

`print(f"Review: {review}")`  
`print(f"Sentiment: {result[0]['label']} (confidence: {result[0]['score']:.3f})")`  
`# Output: "Sentiment: Very Positive (confidence: 0.588)"`

**Analyzing Multiple Reviews:**

`reviews = [`  
    `"The hotel was absolutely amazing! Clean rooms, friendly staff.",`  
    `"Terrible experience. The room was dirty and service was poor.",`  
    `"Good value for money. Breakfast was excellent but WiFi was slow.",`  
    `"Perfect vacation! The agency arranged everything beautifully."`  
`]`

`results = []`  
`for review in reviews:`  
    `result = client.text_classification(review)`  
    `results.append({`  
        `'review': review[:50] + "...",`  
        `'sentiment': result[0]['label'],`  
        `'confidence': result[0]['score']`  
    `})`

`# Calculate satisfaction rate`  
`positive_count = sum(1 for r in results if r['sentiment'] == 'POSITIVE')`  
`satisfaction_rate = (positive_count / len(results)) * 100`

`print(f"Satisfaction Rate: {satisfaction_rate:.1f}%")`  
`print(f"Positive Reviews: {positive_count}/{len(results)}")`

Expected results:

`Satisfaction Rate: 50.0%`  
`Positive Reviews: 2/4`

**Aspect-Based Analysis:**

`def analyze_aspects(review_text):`  
    `aspects = {`  
        `'service': ['staff', 'service', 'reception'],`  
        `'location': ['location', 'area', 'nearby'],`  
        `'amenities': ['wifi', 'pool', 'breakfast'],`  
        `'value': ['price', 'cost', 'value', 'money']`  
    `}`

    `aspect_results = {}`  
    `for aspect, keywords in aspects.items():`  
        `if any(kw in review_text.lower() for kw in keywords):`  
            `# Analyze sentiment for this aspect`  
            `prompt = f"Regarding {aspect}: {review_text}"`  
            `result = client.text_classification(prompt)`  
            `aspect_results[aspect] = {`  
                `'sentiment': result[0]['label'],`  
                `'score': result[0]['score']`  
            `}`

    `return aspect_results`

`# Example usage`  
`complex_review = """`  
`The hotel location was perfect, right in the city center.`   
`However, the room was small and WiFi was terrible.`   
`Staff was very helpful but breakfast was disappointing.`  
`"""`

`aspects = analyze_aspects(complex_review)`  
`for aspect, data in aspects.items():`  
    `print(f"{aspect}: {data['sentiment']} ({data['score']:.3f})")`

Expected results:

`service: NEGATIVE (0.996)`  
`location: NEGATIVE (0.996)`  
`amenities: NEGATIVE (0.995)`

**Example 2: Travel Helper**

**Intent Detection:**

`def detect_intent(user_message):`  
    `intents = [`  
        `"booking request",`  
        `"information inquiry",`  
        `"complaint",`  
        `"price inquiry",`  
        `"general conversation"`  
    `]`

    `results = client.zero_shot_classification(`  
        `user_message,`  
        `candidate_labels=intents,`  
        `model="facebook/bart-large-mnli"`  
    `)`  
      
    `return results`

`# Example usage`  
`message = "Can you help me find cheap hotels in Tokyo?"`  
`intents = detect_intent(message)`  
`for intent in intents:`  
    `print(f"Intent: {intent['label']} (confidence: {intent['score']})")`

Expected results:

`Intent: price inquiry (confidence: 0.33345046639442444)`  
`Intent: booking request (confidence: 0.3236127495765686)`  
`Intent: information inquiry (confidence: 0.27455464005470276)`  
`Intent: complaint (confidence: 0.0424509197473526)`  
`Intent: general conversation (confidence: 0.025931231677532196)`

**Entity Extraction:**

`def extract_travel_entities(message):`  
    `destinations = ['paris', 'tokyo', 'london', 'bali', 'rome', 'new york']`  
    `budget_types = ['budget', 'cheap', 'luxury', 'expensive', 'mid-range']`

    `entities = {`  
        `'destinations': [dest for dest in destinations if dest in message.lower()],`  
        `'budget_type': next((bt for bt in budget_types if bt in message.lower()), None),`  
        `'travelers': None`  
    `}`

    `# Simple number extraction for travelers`  
    `import re`  
    `numbers = re.findall(r'\b(\d+)\s*people|\b(\d+)\s*person', message.lower())`  
    `if numbers:`  
        `entities['travelers'] = int(numbers[0][0] or numbers[0][1])`

    `return entities`

`# Example`  
`message = "I need a budget hotel in Paris for 2 people"`  
`entities = extract_travel_entities(message)`  
`print(entities)`  
`# Output: {'destinations': ['paris'], 'budget_type': 'budget', 'travelers': 2}`

**Example 3: Review Analysis**

**Topic Detection:**

`from tqdm import tqdm`

`def analyze_review_topics(reviews):`  
    `topics = [`  
        `"accommodation quality",`  
        `"customer service",`  
        `"location and accessibility",`  
        `"dining and food",`  
        `"amenities and facilities",`  
        `"value for money"`  
    `]`

    `topic_mentions = {}`

    `for review in tqdm(reviews):`  
        `result = client.zero_shot_classification(`  
            `review,`  
            `candidate_labels=topics,`  
            `model="facebook/bart-large-mnli"`  
        `)`

        `# Get top 2 topics for each review`  
        `for i in range(min(2, len(result))):`  
            `topic = result[i]['label']`  
            `score = result[i]['score']`

            `if topic not in topic_mentions:`  
                `topic_mentions[topic] = {'count': 0, 'total_score': 0}`

            `topic_mentions[topic]['count'] += 1`  
            `topic_mentions[topic]['total_score'] += score`

    `# Calculate averages and sort by frequency`  
    `for topic in topic_mentions:`  
        `topic_mentions[topic]['avg_score'] = topic_mentions[topic]['total_score'] / \`  
            `topic_mentions[topic]['count']`

    `return sorted(topic_mentions.items(), key=lambda x: x[1]['count'], reverse=True)`

`# Example usage`  
`topic_analysis = analyze_review_topics(reviews)`  
`print("Top discussed topics:")`  
`for topic, data in topic_analysis[:3]:`  
    `print(`  
        `f"- {topic}: mentioned {data['count']} times (avg relevance: {data['avg_score']:.3f})")`

Expected results:

`Top discussed topics:`  
`- accommodation quality: mentioned 4 times (avg relevance: 0.508)`  
`- amenities and facilities: mentioned 2 times (avg relevance: 0.305)`  
`- customer service: mentioned 1 times (avg relevance: 0.254)`

**8\. Useful Resources {\#conclusion}**

* [Hugging Face Documentation](https://huggingface.co/docs/inference-providers/)

* [Model Hub](https://huggingface.co/models)

* [Community Forums](https://discuss.huggingface.co/)

* [Pricing Information](https://huggingface.co/pricing)

**Next steps**:

* How about conversational chatbots such as travel assistants?

* How to wrap these functionalities into your software?

* Where to deploy these intelligent modules?

* Very much more to consider...