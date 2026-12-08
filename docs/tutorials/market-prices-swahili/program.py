# Bei za kibanda cha matunda sokoni, kwa shilingi

bei = {"embe": 500, "ndizi": 200, "nanasi": 1500, "chungwa": 300, "parachichi": 700}
kikapu = [("embe", 4), ("ndizi", 6), ("nanasi", 1)]
pesa = 10000


fasili gharama_ya(kikapu):
    gharama = 0
    kwa tunda, idadi katika kikapu:
        gharama = gharama + bei[tunda] * idadi
    rudisha gharama


kwa tunda, idadi katika kikapu:
    thamani = bei[tunda] * idadi
    chapisha(f"{tunda} {idadi} x {bei[tunda]} = {thamani}")

gharama = gharama_ya(kikapu)
chapisha(f"Jumla: shilingi {gharama}")

ikiwa pesa >= gharama:
    chenji = pesa - gharama
    chapisha(f"Umelipa {pesa}. Chenji yako ni {chenji}. Asante!")
    # Kwa chenji hiyo, unaweza kununua maembe mangapi zaidi?
    maembe = 0
    wakati chenji >= bei["embe"]:
        chenji = chenji - bei["embe"]
        maembe = maembe + 1
    chapisha(f"Kwa chenji hiyo unaweza kununua maembe {maembe} zaidi.")
vinginevyo:
    chapisha(f"Unahitaji shilingi {gharama - pesa} zaidi.")
