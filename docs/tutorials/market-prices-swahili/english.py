# Bei za kibanda cha matunda sokoni, kwa shilingi

bei = {"embe": 500, "ndizi": 200, "nanasi": 1500, "chungwa": 300, "parachichi": 700}
kikapu = [("embe", 4), ("ndizi", 6), ("nanasi", 1)]
pesa = 10000


def gharama_ya(kikapu):
    gharama = 0
    for tunda, idadi in kikapu:
        gharama = gharama + bei[tunda] * idadi
    return gharama


for tunda, idadi in kikapu:
    thamani = bei[tunda] * idadi
    print(f"{tunda} {idadi} x {bei[tunda]} = {thamani}")

gharama = gharama_ya(kikapu)
print(f"Jumla: shilingi {gharama}")

if pesa >= gharama:
    chenji = pesa - gharama
    print(f"Umelipa {pesa}. Chenji yako ni {chenji}. Asante!")
    # Kwa chenji hiyo, unaweza kununua maembe mangapi zaidi?
    maembe = 0
    while chenji >= bei["embe"]:
        chenji = chenji - bei["embe"]
        maembe = maembe + 1
    print(f"Kwa chenji hiyo unaweza kununua maembe {maembe} zaidi.")
else:
    print(f"Unahitaji shilingi {gharama - pesa} zaidi.")
