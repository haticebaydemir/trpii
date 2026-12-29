# Entegrasyonlar

## HTTP servisi

```bash
pip install "trpii[model,server]"
trpii serve --model models/berturk-v4
```

| İstek | Gönderilen | Dönen |
|---|---|---|
| `POST /v1/mask` | `text`, isteğe bağlı `session_id` | `session_id`, `masked`, `entities` |
| `POST /v1/restore` | `session_id`, `text` | `text` |
| `POST /v1/audit` | `session_id`, `text` | `clean`, `leaked`, `new` |
| `POST /v1/forget` | `session_id` | `forgotten` |
| `GET /health` | | `status`, `version`, `model` |

```bash
curl -s localhost:8080/v1/mask -H "Content-Type: application/json" \
  -d '{"text": "Ben Ahmet Yılmaz, numaram 0532 123 45 67"}'
```

Aynı konuşmanın sonraki mesajında dönen `session_id` değerini gönderin; aynı kişi aynı yer tutucuyu alır.

- Servis varsayılan olarak yalnızca bu bilgisayardan erişilir. Dışarı açmak için `TRPII_API_KEY` ortam
  değişkeni zorunludur; istekler `Authorization: Bearer <anahtar>` başlığı taşımalıdır. TLS'i önüne
  koyacağınız ters vekil sunucu sağlamalıdır.
- Gerçek değerler yalnızca bellekte durur, 30 dakika kullanılmayan oturum silinir. Servis yeniden
  başlarsa oturumlar kaybolur. Birden çok süreç (worker) çalıştırılırsa oturumlar paylaşılmaz.
- İstekler loglanmaz; hata cevapları gönderilen metni tekrar etmez.

## LiteLLM

LLM sağlayıcısına giden isteği maskeler, cevabı kullanıcıya dönerken geri yükler.

```yaml
# config.yaml
guardrails:
  - guardrail_name: trpii
    litellm_params:
      guardrail: trpii.integrations.litellm.TrpiiGuardrail
      mode: [pre_call, post_call]
      default_on: true
      model_path: models/berturk-v4
      terms: ["Proje Atlas"]   # isteğe bağlı: labels, allow, terms, speech, instructions
```

- Sistem mesajları, araç çağrıları ve parça parça gelen (streaming) cevaplar desteklenir.
- Maskelenemeyen istek gönderilmez, hata döner.
- LiteLLM loglarına yer tutuculu metin yazılır, gerçek değer yazılmaz.
- Sistem mesajındaki kurum adları da maskelenir. Örneğin kendi şirketinizin adını `allow` ile dışarıda
  bırakabilirsiniz.
- Cevabı geri yükleme OpenAI sohbet ve metin tamamlama biçimlerinde çalışır. Responses API ve Anthropic
  biçiminde istek maskelenir ama cevap yer tutucularla döner.
- Mesajların bütün metin alanları maskelenir (düşünme metni, araç girdisi, belge ve bilinmeyen alanlar
  dahil). Açık kalanlar yalnızca kimlikler, tür adları ve bağlantılardır.
- Görseller, ses dosyaları ve bağlantıların (URL) içi taranmaz.
- İsteğin `user` alanı ve araç tanımları (`tools`) olduğu gibi gider. LiteLLM `user` alanını kullanım
  takibinde kullanır; oraya e-posta gibi kişisel veri yazmayın.

LiteLLM 1.115.1 ile gerçek bir proxy üzerinde denendi.
