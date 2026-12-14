# Araştırma Notları

Tasarım kararlarını destekleyen dış kaynakların özeti. Uyarı: FDE değerlendirme kriterleri şirketlerin resmi rubriklerinden değil, mülakat hazırlık kaynaklarından ve aday deneyimlerinden derlenmiştir. Model ve performans rakamlarının bir kısmı blog kaynaklıdır; üretim kararından önce doğrulanmalıdır.

## FDE değerlendirmesinde öne çıkanlar

- Çözüme atlamadan önce problemi çerçevelemek: kim soruyor, cevap hangi karara gidiyor. En sık ceza alan hata doğrudan araç ve mimariye atlamak. ([Exponent – Palantir FDE](https://www.tryexponent.com/guides/palantir-forward-deployed-engineer-interview), [Exponent – decomposition](https://www.tryexponent.com/blog/decomposition-interview))
- Kararları müşteri ihtiyacına bağlamak ve takip sunumunda savunabilmek; eval tasarımı önemli bir odak. ([Exponent – OpenAI FDE](https://www.tryexponent.com/guides/openai-forward-deployed-engineer-interview))
- Belgelenmiş gerekçe, test kanıtı, güvenlik ve operasyonel riskler, tek komutla çalışan repo. ([Interview Kickstart](https://interviewkickstart.com/blogs/articles/forward-deployed-engineer-take-home-assignment))
- Aşırı karmaşıklıktan kaçınmak. ([Exponent – Labelbox](https://www.tryexponent.com/guides/labelbox-forward-deployed-engineer-interview))

## Text-to-SQL agent pratikleri

- Doğruluğu en çok artıran şey daha büyük model değil, iş tanımlarını içeren bir semantic layer. ([Towards AI](https://pub.towardsai.net/your-text-to-sql-agent-doesnt-need-a-better-model-it-needs-onboarding-9e54909c54ab), [Cube](https://cube.dev/articles/semantic-layer-for-ai-agents-2026))
- Salt okunurluk prompt ile sağlanamaz; OWASP "Excessive Agency" riski 2026 listesinde 3. sırada. ([OWASP LLM06](https://genai.owasp.org/llmrisk/llm06/), [OWASP 2026](https://genai.owasp.org/llm2026/llm032026-excessive-agency/))
- Katmanlı koruma: `mode=ro` + `query_only`, SQLite authorizer (`mode=ro` ATTACH edilen veritabanlarını kapsamaz), sqlglot AST kontrolü, zaman aşımı ve satır sınırı. ([Heimdallm](https://heimdallm.readthedocs.io/en/main/blog/posts/safe-sql-execution.html))
- Cevapsız sorularda reddetme ayrı bir metrik olmalı: TrustSQL'de yüksek ceza altında hiçbir yöntem "hep reddet" taban çizgisini tutarlı biçimde geçemedi. ([TrustSQL](https://arxiv.org/html/2403.15879v6))

## Eval

- SQL metni değil, çalıştırma sonucu karşılaştırılır; sıra yalnızca soru sıralama istiyorsa önemlidir. ([Text2SQL eval zorlukları](https://arxiv.org/pdf/2501.18197))
- Spider 2.0 gibi gerçekçi çok adımlı görevlerde başarı, tek sorguluk benchmark'lara göre çok düşük. ([Spider 2.0](https://www.arxiv.org/pdf/2411.07763))
- Deterministik puanlayıcı öncelikli; LLM hakemi yalnızca açık uçlu kısımlarda, rubrikle ve boyut başına ayrı. Pozitif ve negatif örnekler birlikte; pass^k ile tutarlılık. ([Anthropic – Demystifying evals for AI agents](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents))

## Bakım notu sınıflandırma

- NIST "Technical Language Processing": bakım iş emri metinleri jargon, yazım hatası ve kısaltma içerir; etiketleme pahalıdır. ([NIST TLP](https://www.nist.gov/node/1672906))
- ISO 14224 arıza modu sınıflandırmasında ince ayarlı GPT-3.5 F1 0,80; klasik sınıflandırıcı 0,60; kutudan çıktığı gibi GPT-3.5 0,46. LLM'in otomatik kazandığı varsayılmamalı. ([Stewart, Hodkiewicz & Li, 2023](https://arxiv.org/abs/2309.08181))
- Sözel güven skorları aşırı iyimser ve 90–100'de toplanıyor; logprob veya örnekleme oyu tercih edilmeli. ([logprobs vs sözel güven](https://dev.to/ji_ai/why-token-logprobs-beat-asking-your-llm-how-confident-it-is-4jk1))

## On-prem servisleme

- vLLM: çok kullanıcılı servis için varsayılan; OpenAI-uyumlu API ve tool calling (model ailesine uygun `--tool-call-parser` gerekir). Ollama/llama.cpp prototip için kolay ama eşzamanlılıkta yavaşlar. ([vLLM tool calling](https://docs.vllm.ai/en/stable/features/tool_calling/))
- Aday açık modeller (2026 sonu, doğrulanmalı): Qwen 3.5 ailesi, Gemma 4 (Apache 2.0), Mistral Small 3.x. Türkçe tool calling için halka açık benchmark bulunamadı; kendi eval setimizle karşılaştırma önerilir. Türkçe'ye özel ince ayarlı modeller genel çok dilli modelleri çoğunlukla geçemiyor. ([CETVEL](https://arxiv.org/pdf/2508.16431))
- Kaba donanım hesabı: ~30B model FP8 ≈ 30–35 GB, 4-bit ≈ 18 GB + KV cache. Tek 48 GB GPU küçük ekip için yeterli; 80 GB eşzamanlılık payı verir.
- Yetkilendirme LLM dışında: SSO/LDAP, rol bazlı view'lar, sorgu ve sonuç denetim kaydı. Prompt ile filtreleme üretimde yetersiz kalmıştır. ([AWS RLS agent](https://aws.amazon.com/blogs/machine-learning/multi-tenant-llm-analytics-with-row-level-security-how-we-built-a-secure-agent-on-aws/))
- İzleme: self-host Langfuse (iz, prompt versiyonlama, kullanıcı geri bildirimi skorları), OpenTelemetry. ([Langfuse](https://langfuse.com/docs))
- Versiyonlama: model + prompt + semantic layer + eval seti birlikte; eval her sürümde regresyon kapısı.

## Bakım KPI'ları

- MTTR = toplam onarım süresi / onarım sayısı (bekleme süresinin dahil olup olmadığı belirtilmeli); MTBF = çalışma süresi / arıza sayısı; kullanılabilirlik ≈ MTBF / (MTBF + MTTR). ([Reliamag KPI](https://reliamag.com/guides/maintenance-reliability-kpi-reference/), EN 15341)
- Sık atıf yapılan hedefler (gösterge niteliğinde): planlı iş %80–90, reaktif iş <%10, PM uyumu >%90.
- "Bad actor" analizi: Pareto'yu kritiklikle çaprazla; sıralama metriği (sayı, duruş, maliyet) sonucu değiştirir, hangisinin kullanıldığı açıkça yazılmalı. ([Reliabilityweb](https://reliabilityweb.com/articles/entry/bad-actor-program))
