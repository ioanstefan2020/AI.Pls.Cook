# PPC mentor notes (14.11.2026), original Romanian + English meaning

> Source: the team's notes from mentor conversations. Where these notes and the research doc differ, **these notes win**. English is a faithful paraphrase; the Romanian is kept for nuance.

## A. Zones, scale, the GIS team
- RO: *Zona e de la transformator la transformator, Iuliu Maniu are 4 zone, da un sat poate avea doar unu. Search bar cu locație sau id.*
  EN: A zone runs from transformer to transformer. Iuliu Maniu (a big Bucharest boulevard) has 4 zones; a village may have only one. **Needs a search bar by location or ID.**
- RO: *7 oameni de GIS pe 12 județe, București ar lua cam un an de zile să verifici, nu e destul de rapid, nu e eficient să trimiți 300 de oameni, când poți folosi Google Maps prin satelit.*
  EN: 7 GIS people for 12 counties. Checking Bucharest would take about a year. Sending 300 people isn't efficient when you can use Google Maps / satellite. So: **something "Google Maps-like".**
- RO: *Echipa de 7 face verificare, introducere, are nevoie și de input.*
  EN: The team of 7 does verification and data entry. **It needs input.**
- RO: *Echipa astăzi vrea să facă sectorul 4, primește datele toate, le verifică cu ce se întâmplă, vede diferențe, se validează automat de AI sau dacă nu se trimite om acolo și vede realitatea; în ambele situații se updatează harta.*
  EN: Workflow: "today we do Sector 4". Receive all data, check against reality, see differences. **Either AI validates automatically, or a person is sent to see the reality. Either way the map is updated.**
- RO: *E practic tool de suport pentru echipa de GIS, ca suport pe lângă ce aveau deja.*
  EN: **A support tool for the GIS team, next to what they already have.**

## B. Inputs
- RO: *Rețeaua nu mai e pe stânga, e pe dreapta: mesaj de la electricieni. Avem date de input: date de racordare, satelit, Google Maps, oameni care sesizează.*
  EN: Example input: "the network is no longer on the left, it's on the right", a message from electricians. Inputs: **connection data, satellite, Google Maps, people reporting problems.**
- RO: *Avem input: documente de racordare, date din smart meters, harta GIS, harta Google Maps, tot ce trebuie și avem acces: racordări, cereri etc. Inputul cel mai mare posibil: Maps, satelit, Airbus.*
  EN: We have access to **connection documents, smart-meter data, the GIS map, Google Maps, connection requests**. Use the biggest input possible: Maps, satellite, **Airbus** (imagery).
- RO: *Trebuie suprapuse toate inputurile posibile: de sus satelit, din side mașină, plus schema, plus chestii verificate fizic de electricieni.*
  EN: **Overlay every possible input: satellite from above, street-side from a car, the schema, things physically verified by electricians.**
- RO: *Inputuri din racordare și investiții pe care le știm sigur, dar sunt cam 30% din total, nu e destul; avem totuși plan pe 30 de ani, în timp le actualizez și știu traseele.*
  EN: Connection and investment inputs are certain but only **~30% of the total**. There is a 30-year plan, so routes get updated over time.
- RO: *Avem sample din GIS simplificat, restul de pe net. Racordările au coordonate sau adresă, sau succesiuni de segmente pe puncte, pot fi și tip text.*
  EN: **We have a simplified GIS sample; the rest comes from the internet.** Connection records have **coordinates, or an address, or sequences of segment points, or plain text.**
- RO: *Datele se pot integra: curent, tensiune, putere de la smart meter; pot fi integrate din aplicațiile sursă, dar e data lake și se consumă de oriunde; să integrăm toate tipurile de date.*
  EN: Data can be integrated: **current, voltage, power from smart meters**, from the source applications. It's a **data lake, consumed from anywhere: integrate all data types.**
- From the other mentor (Ioan's notes): access to smart-meter data (consumption, number of consumers, operating hours); maintenance, operational and investment data from companies.

## C. Priorities and thresholds
- RO: *Trebuie rezolvate chestiile mari, ignorate chestii sub 1 metru.*
  EN: **Fix the big things. Ignore anything under 1 metre.**
- RO: *Main point rămâne totuși suprapunerea de date și verificarea a orice pe el, să fie cât mai curate. Visul totuși.*
  EN: **The main point remains overlaying the data and checking everything against it, as clean as possible.** That's the dream.
- RO: *De exemplu s-a băgat giratoriu, s-a săpat sub el și de fapt firul trecea acum pe lângă el; eu trebuia să citesc cererea aia (documentul) și aflam că s-a mutat.*
  EN: Example: **a roundabout was built, they dug under it, and the cable now runs beside it. Only by reading that request document would you learn it moved.** (Our demo case.)
- RO: *Mai bine să funcționeze bine manual și apoi automatizezi să-ți dea semnalizări, dar mai important să aibă conceptul; e bun.*
  EN: **Better that it works well manually first, then automate the alerts. The concept matters most.** The concept is good.
- RO: *Avem input și sample și vedem că funcționează, măcar pe puțini locuitori, pe o localitate; nu merge încă pe București, dar e important să meargă acum pe ceva mic.*
  EN: **Make it work on a small locality now.** Not Bucharest yet.

## D. The field electrician (the person hurt most)
- RO: *Eroarea afectează cel mai mult pe omul din teren. Cineva n-are curent, mă duc și trebuie să verific prin fire până la postul de transformare, și durează până îl găsesc; dacă am harta GIS pot să mă duc direct la transformator, nu pierd timp, userul primește repede energia înapoi. Sunt foarte multe fire și e complicat de găsit.*
  EN: **The error hurts the field worker most.** With no power at a house they trace wires back to the transformer post, which takes long. With a correct GIS map they go straight to the transformer and the customer gets power back fast. There are a lot of wires; it's hard to find.
- RO: *O îmbunătățire: să apeși pe casă să te ducă automat pe GIS spre cel mai apropiat transformator.*
  EN: **Tap a house → the GIS takes you to the nearest (connected) transformer.**
- RO: *Când nu avem grad de încredere, să nu trimită fix acolo; să trimită întâi la transformatoarele X, Y, Z și să verifice acolo; se salvează timp.*
  EN: **When trust is low, don't send them to the exact spot. Send them first to transformers X, Y, Z to check there.** Saves time.
- RO: *Idee aplicație pe mobil pentru cei din field: vizualizarea datelor ca extensie și sursă de colectare date; să poată da poze și videouri unde vede că rețeaua nu e ok, sursă sigură de informații; să poată vedea clar în ea GIS-ul și unde e problema, cel mai apropiat transformator la care e conectată casa. Nu știm ce i-ar putea convinge să facă poze la rețele electrice, tho.*
  EN: **Mobile app for field crews:** view the data, and collect data by **sending photos/videos where the network looks wrong (a trusted source)**. See the GIS and the **nearest transformer the house is connected to.** Open question: **what would convince them to take photos?**

## E. Trust, provenance, learning
- RO: *Poate fi apelat pentru completare sau corectare, în paralel actualizare permanentă; avem date permanente actuale, suprapun, vedem ce avem, ce nu avem, ce trebuie completat; introducem grad de încredere la toate și vedem calitatea analizei.*
  EN: Used for **completion or correction**, with **continuous updating in parallel**. Overlay current data, see what we have, what's missing, what needs completing. **Put a trust level on everything** and see the quality of the analysis.
- RO: *N-avem încredere: aș calcula scor de încredere al rezultatului; aș merge pe hartă, aș afișa cele mai relevante informații de la baza analizei, efectiv informația sau poza de la care m-am folosit pentru a lua decizia aia. Evoluează în timp. Cyber by design. Ideea e că vedem ce date au fost folosite pentru decizie și dacă utilizatorul zice că am avut dreptate creștem gradul de încredere al acelei resurse; dacă nu, scădem gradul de încredere al acelei resurse.*
  EN: **Compute a trust score for each result. On the map show the most relevant information behind it: the actual data or photo the decision was based on. It evolves over time. Cyber by design. We see which data was used for a decision; if the user says we were right, raise that source's trust; if not, lower it.**

## F. Grid model and attributes
- RO: *Modelarea rețelei de la stație până la clientul final. La final, clientul final pot fi și prosumatorii și producătorii; prosumatorii au 2-way. E fiecare importantă informația pentru modelul de rețea. Diferența între un stâlp, conductor, transformator de pe stâlp, cutie de distribuție, cutie cu ramificații, post de transformare, rețea aeriană, rețea subterană; se ramifică și apoi ajunge la clienți. Rețea de medie tensiune în stație de transformare; stațiile sunt legate prin linii de înaltă tensiune. Avem date conductori; clientul are un cod, după cod e baza de date separată, despre material și cât de lung e.*
  EN: **Model the grid from the substation to the final client. Clients can be consumers, prosumers (2-way) and producers.** Every piece of information matters. **Distinguish pole, conductor, pole-mounted transformer, distribution box, branching box, transformer post, overhead network, underground network.** It branches, then reaches the clients. MV in the transformer substation; substations are linked by HV lines. **We have conductor data. The client has a code, and that code points to a separate database with material and length.**
- RO: *Să antrenăm agentul pentru modelarea rețelei, să fie o modelare: stâlp să fie un element, să pot da click pe ele să văd atribute, să pot da click pe fir să văd atribute, să văd path între casă, fir și transformator; să fie diferențiere clară de design între tipurile de stâlpi, fire etc.*
  EN: **Every pole is an element; click it to see attributes. Click a wire to see attributes. See the path house → wire → transformer. Clear visual difference between pole types, wire types, etc.**
- RO: *Atribut underground/aerian + secțiune, tip de material; pot fi diferențiate pe culori.*
  EN: **Attributes underground/overhead, section, material type, differentiated by colour.**
- RO: *Altă idee: hartă interactivă completă pentru ei (și separat pentru electricieni), să vadă datele despre tot ce e nevoie, legături între chestii, shortest path, where could the issues be.*
  EN: **A complete interactive map for the GIS team (and a separate one for electricians):** all data, the links between things, shortest path, where the issues could be.
- RO: *Pot avea și informații legate de posibile atribute, secțiune etc.; în proiectare sunt supradimensionate; nu poți schimba oricând rețeaua, că e cost mare.*
  EN: Attributes like section are known from design and are **over-dimensioned in design**. The network isn't changed often because it's expensive.

## G. N-1 and outages
- RO: *Rețelele sunt proiectate să reziste la N-1: dacă ai două rețele pe străzi diferite și la un moment dat se buclează, dacă am avarie pot să închid și să preiau prin linia cealaltă. 60% se poate prelua în caz de avarie.*
  EN: **N-1 design: two networks on different streets loop at some point. In a fault, switch over and feed from the other line. ~60% can be taken over in a fault.**
- RO: *Scopul updatării datelor GIS: ai outage într-un nod și încă unul aproape; poți deduce că sunt pe același circuit, să vezi că sunt legați, să fie deștept să facă analiza pe baza întreruperilor, pentru a corela informații legate de topologia clienților.*
  EN: **One outage at a node and another one nearby: infer they're on the same circuit.** Be smart: **analyse interruptions to correlate client topology.**

## H. Dashboard, investments
- RO: *Trebuie și dashboard care să arate changes in distributed systems.*
  EN: **A dashboard showing changes in the distributed system.**
- RO: *Also update real de date rapid; pentru investiții să fie în timp real, volum mare de date.*
  EN: Fast, real updates; for investments, real time and high data volume. (Pitch angle; not a 48h feature.)
- Other mentor (Ioan's notes): prediction (when power is needed, when an outage will come, when the grid produces enough to sell); outage and consumption maps; *"money is most important"*; "PPC calls our API, we have real-time data, prediction is key; not deep learning, just ML". **Decision:** pitch slide "what a clean model unlocks", not a feature (MASTER-PLAN section 16).

## I. User-research questions (Bogdan, to ask PPC)
Who notices first that the GIS map is wrong (dispatcher, connections designer, field crew)? How many times a week does a crew find a mismatch? What did the last mismatch cost (extra truck trip, slower restoration, study done twice)? What does a technician do when the map is wrong (call, paper sketch, ignore)? Why don't finished works reach the GIS (no time, no form, data-entry backlog)?
