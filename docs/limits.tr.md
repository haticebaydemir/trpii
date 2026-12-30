# trpii neyi korur, neyi korumaz?

[English](limits.md)

trpii, bilgisayarınızdan çıkan kişisel veriyi azaltır. Sıfıra indirmez.

## Neyi korur?

- README'de sayılan türleri, Türkçe yazılı metinde ve Türkçe konuşma dökümünde.
- Gerçek değerler programın dışına çıkmaz: bellekte tutulur, diske ya da kayıt dosyalarına yazılmaz.
- Cevapta, yabancı sitelere giden bağlantılara gerçek değer yazılmaz. Hangi araçların gerçek değer alacağını
  da siz seçebilirsiniz.
- Bir istek maskelenemezse LiteLLM guardrail'i onu göndermez.

## Neyi korumaz?

**Kaçırdığı olur.** Başkalarının hazırladığı veride yaklaşık her 10 değerden 1'i, konuşma dökümünde her
7 değerden 1'i tam maskelenmedi. Orada en zayıf olduğu türler adres, telefon ve kurum.

**Değerlerin çevresindeki metin kalır.** "Salı günü ameliyat olan belediye başkanı" cümlesinde ad yok ama tek
bir kişiyi gösteriyor. trpii şunlara dokunmaz:

- tek başına şehir, tarih ya da meslek,
- sağlık, din, görüş ve kişinin kendisi hakkında anlattığı öteki şeyler,
- poliçe, müşteri, sipariş ve dosya numaraları. Bildiğiniz bir numarayı `terms` ile ekleyebilirsiniz.

**Maskeli metin anonim değildir.** Oturumu elinde tutan onu geri çevirebilir, bağlam da kişiyi ele verebilir.
Bu, takma adlı veridir; GDPR gibi yasalar onu kişisel veri saymaya devam eder. trpii kullanmak tek başına
yasaya uyum sağlamaz.

**Bunların içine bakılmaz:** görseller, ses dosyaları, metin olmayan ekler, bağlantıların içeriği, isteğin
`user` alanı ve araç tanımları.

**Parçalı numaralar.** Mesajlara bölünen numara, LiteLLM'de olduğu gibi bütün konuşma birlikte gönderilince
bulunur. Mesajlar tek tek gelirse, numara sorulmadıkça ya da duyurulmadıkça ilk parça gitmiş olabilir. Birkaç
mesaja bölünerek *söylenen* numaralar birleştirilmez.

**Başka diller** denenmedi.

## Cevaplara etkisi

- **Küçük dil modelleri yanlış kişiye sesleniyor.** gemma3:4b, mektupların %60'ında yazana seslendi; maskesiz
  metinde bu %93'tü. gemma3:12b'de böyle bir sorun çıkmadı. Küçük modelin yazdığı mektubu bakmadan göndermeyin.
- **Gereksiz maskeleme.** Cümle başındaki "Harika", "Öff" gibi sözler bazen ad sanılıyor. Cevapta yerine konur
  ama dil modeli o sözcüğü görmemiş olur.
- **Cevapta yer tutucu kalabilir**, dil modeli onu tanınmayacak kadar değiştirirse ya da kendisi uydurursa.
  `session.audit(cevap)` bunu değil, dil modelinin açıkça yazdığı kişisel veriyi bulur.
- **Aynı adlı iki kişi**, yalnızca birinin tam adı biliniyorsa tek kişi sanılabilir. Geri yüklenen metin yine
  doğrudur ama dil modeli ikisini karıştırabilir. Kapatmak için `link_people=False`.

## Kullanmadan önce

1. Kendi metinlerinizde, kullanma hakkınız olan veriyle deneyin ve kaçanları sayın.
2. Var olan önlemlerinizi bırakmayın: erişim hakları, sözleşmeler, silme kuralları.
3. Tek bir kaçağın bile fazla olduğu yerde maskeli metne bir insan baksın.
4. Fazladan maskelemeyi yeğliyorsanız eşiği düşürün: `Session(..., threshold=0.02)`.

Bir kaçak mı buldunuz? Lütfen **uydurma** bir örnekle bildirin, gerçek veri yazmayın.
