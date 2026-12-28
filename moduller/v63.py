# -*- coding: utf-8 -*-
"""THEDLAX BOT - v63: yerel müzik bestecisi (1000+ tür, serbest metni anlar, dış yapay zekaya gitmez)"""
import io
import sys
import time
import random
import asyncio

import discord
from discord.ext import commands

# aile: tür listesi  (ad bpm kip; ...)   kip: M majör m minör d dorian p frig/uşşak l lidyen x miksolidyen h hicaz n nihavent b blues q majör pent. r minör pent.
# aile: tür listesi  (ad bpm kip; ...)   kip: M majör m minör d dorian p frig/uşşak l lidyen x miksolidyen h hicaz n nihavent b blues q majör pent. r minör pent.
TUR_KAYNAK = """
house: House 124 m; Deep House 122 m; Tech House 126 m; Progressive House 124 m; Acid House 125 m; Afro House 120 m; Tropical House 100 M; Future House 126 m; Electro House 128 m; Funky House 124 d; Chicago House 122 M; Disco House 122 d; Minimal House 124 m; Latin House 124 m; Garage House 124 M; Bass House 128 m; Melodic House 122 m; Organic House 118 d; Piano House 124 M; Jackin House 126 m; Soulful House 122 d; Vocal House 124 M; Slap House 124 m; Ghetto House 130 m; Hard House 150 m; Italo House 125 M
techno: Techno 130 m; Minimal Techno 128 m; Detroit Techno 128 m; Acid Techno 135 m; Industrial Techno 140 m; Dub Techno 124 m; Melodic Techno 124 m; Peak Time Techno 132 m; Berlin Techno 132 m; Hypnotic Techno 128 m; Ambient Techno 118 m; Schranz 150 m; Electro 128 m; EBM 120 m; Industrial 125 m; Dark Techno 135 m; Raw Techno 138 m; Warehouse 132 m
hard: Gabber 175 m; Hardstyle 150 m; Hardcore 170 m; Happy Hardcore 170 M; Rawstyle 150 m; Hard Techno 145 m; Frenchcore 200 m; Uptempo Hardcore 190 m; Hard Trance 145 m; Euphoric Hardstyle 150 M; Terrorcore 220 m; Speedcore 220 m
trance: Trance 138 m; Progressive Trance 132 m; Psytrance 145 m; Goa Trance 140 m; Uplifting Trance 138 M; Vocal Trance 136 M; Tech Trance 140 m; Acid Trance 138 m; Dream Trance 135 M; Full On 145 m; Dark Psytrance 148 m; Eurotrance 140 m; Balearic Trance 130 M; Hi Tech Psytrance 170 m
edm: EDM 128 m; Big Room 128 m; Future Bass 150 M; Complextro 128 m; Moombahton 108 m; Eurodance 135 M; Eurobeat 150 m; Hi NRG 130 m; Electropop 118 M; Electro Swing 125 d; Nu Disco 120 d; Dance 124 M; Club 126 m; Festival 128 M; Progressive EDM 128 m; Trap EDM 150 m; Mashup 126 m; Future Rave 130 m; Rave 140 m; Breaks 130 m; Elektronik 126 m; Electronic 126 m
synthw: Synthwave 100 m; Retrowave 105 m; Outrun 110 m; Darksynth 115 m; Vaporwave 80 m; Future Funk 120 d; Chillwave 100 M; Synthpop 118 M; Cyberpunk 110 m; Dreamwave 95 M; Italo Disco 125 m; New Wave 125 M; Electropunk 130 m; Futurepop 125 m; Retro Synth 105 m
dnb: Drum and Bass 174 m; DnB 174 m; Liquid Drum and Bass 172 M; Neurofunk 174 m; Jungle 165 m; Jump Up 174 m; Darkstep 175 m; Techstep 174 m; Drumfunk 170 m; Breakcore 180 m; Breakbeat 130 m; Big Beat 125 m; UK Garage 130 d; 2 Step 130 m; Speed Garage 132 m; Grime 140 m; Footwork 160 m; Juke 160 m; Bassline 135 m; Ragga Jungle 165 m; Atmospheric Drum and Bass 170 m; Intelligent Drum and Bass 172 m
bass: Dubstep 140 m; Brostep 140 m; Riddim 150 m; Melodic Dubstep 140 M; Chillstep 140 M; Future Garage 130 m; Bass Music 140 m; Trapstep 140 m; Deathstep 140 m; Tearout 150 m; Neurostep 145 m; Drumstep 170 m; UK Bass 135 m; Glitch Hop 110 m; Glitch 120 m; IDM 120 m; Wonky 130 m; Hybrid Trap 140 m; Halftime 87 m
hiphop: Hip Hop 90 m; Boom Bap 90 m; Old School Hip Hop 95 M; Jazz Rap 88 d; Conscious Rap 88 m; Gangsta Rap 92 m; West Coast Hip Hop 94 m; East Coast Hip Hop 92 m; Southern Hip Hop 85 m; Crunk 75 m; Cloud Rap 70 m; Underground Hip Hop 90 m; Alternative Hip Hop 92 d; Rap 92 m; Turkish Rap 92 h; Türk Rap 92 h; Anadolu Rap 95 h; Drill 140 m; UK Drill 140 m; Mumble Rap 70 m; Emo Rap 75 m; Hyphy 100 m; G Funk 92 d; Chopped and Screwed 65 m; Horrorcore 85 m; Trap Soul 70 m; Pop Rap 100 M; Rap Rock 100 m; Hardcore Hip Hop 92 m; Political Hip Hop 90 m; Freestyle 90 m; Battle Rap 92 m; Kurdish Rap 92 h; Arabic Rap 92 h; Latin Rap 95 m; Christian Hip Hop 90 M; Dirty South 80 m; Miami Bass 130 m; Nerdcore 100 M; Abstract Hip Hop 85 m; Instrumental Hip Hop 85 m; Hip Hop Soul 85 d
trap: Trap 140 m; Latin Trap 140 m; Trap Metal 140 m; Phonk 130 m; Drift Phonk 140 m; Memphis Rap 125 m; Dark Trap 140 m; Hard Trap 150 m; Arabic Trap 135 h; Türk Trap 140 h; Turkish Trap 140 h; Anadolu Trap 140 h; Rage 150 m; Plugg 150 m; Pluggnb 140 m; Melodic Trap 140 m; Cloud Trap 135 m; Bass Trap 140 m; Sad Trap 130 m; Hyper Trap 150 m; Festival Trap 150 m; Jersey Club 140 m; Baltimore Club 130 m; Brazilian Phonk 140 m
lofi: Lofi 76 d; Lo Fi Hip Hop 78 d; Chillhop 85 d; Chillout 100 M; Downtempo 95 m; Trip Hop 85 m; Bossa Nova 120 d; Lounge 100 d; Smooth Jazz 95 d; Acid Jazz 105 d; Nu Jazz 110 d; Easy Listening 90 M; Study Music 70 M; Jazzhop 85 d; Coffee Shop 90 d; Cafe Music 95 M; Elevator Music 90 M; Muzak 90 M; Chill 90 M; Lofi House 110 d; Lofi Chill 75 d; Sad Lofi 70 m; Rainy Day 70 m; Late Night 72 m; Midnight 70 m; Sunset 88 M; Morning 90 M; Beach 100 M; Summer 105 M; Winter 70 m
ambient: Ambient 70 M; Dark Ambient 60 p; Drone 60 m; New Age 70 l; Meditation 60 q; Sleep Music 55 q; Spa 60 q; Nature Ambient 55 q; Space Ambient 58 l; Cinematic Ambient 65 m; Minimalism 80 M; Neoclassical 70 m; Soundscape 60 m; Healing 60 q; Yoga 65 q; Relaxation 60 M; Binaural 60 q; Zen 62 q; Deep Space 55 p; Ethereal 65 l; Atmospheric 68 m; Isolationism 55 p; Psybient 70 m; Berlin School 90 m; Kosmische 100 m
rock: Rock 120 m; Hard Rock 125 m; Soft Rock 100 M; Alternative Rock 118 m; Indie Rock 122 M; Garage Rock 140 m; Psychedelic Rock 110 x; Progressive Rock 115 m; Blues Rock 105 b; Southern Rock 112 x; Glam Rock 120 M; Art Rock 110 d; Math Rock 130 m; Surf Rock 150 m; Rockabilly 160 M; Rock and Roll 150 M; Stoner Rock 90 m; Folk Rock 105 M; Country Rock 110 M; Arena Rock 118 M; Emo 150 m; Post Rock 100 m; Britpop 125 M; Anatolian Rock 110 h; Anadolu Rock 110 h; Turkish Rock 118 m; Türk Rock 118 m; Pop Rock 118 M; Funk Rock 110 d; Post Grunge 115 m; Grunge 120 m; Gothic Rock 100 m; Industrial Rock 110 m; Noise Rock 130 m; Krautrock 110 d; Space Rock 100 l; Shoegaze 100 M; New Rock 125 m; Classic Rock 118 x; Heartland Rock 115 M; Jangle Pop 120 M; Instrumental Rock 118 m; Acoustic Rock 100 M; Piano Rock 110 M; Desert Rock 100 h; Oriental Rock 110 h
punk: Punk Rock 170 m; Punk 170 m; Pop Punk 180 M; Post Punk 130 m; Hardcore Punk 190 m; Ska Punk 170 M; Skate Punk 190 M; Oi 170 m; Garage Punk 160 m; Street Punk 170 m; Anarcho Punk 180 m; Folk Punk 160 M; Celtic Punk 150 M; Crust Punk 180 m; Riot Grrrl 160 m; Emo Punk 170 m; Melodic Hardcore 180 m; Synth Punk 150 m; Deathrock 130 m; Horror Punk 170 m; Cowpunk 150 M
metal: Heavy Metal 130 m; Thrash Metal 180 m; Death Metal 190 m; Black Metal 180 m; Doom Metal 60 m; Power Metal 170 M; Symphonic Metal 150 m; Progressive Metal 120 m; Folk Metal 150 d; Metalcore 160 m; Deathcore 170 m; Groove Metal 110 m; Sludge Metal 70 m; Speed Metal 190 m; Gothic Metal 100 m; Industrial Metal 120 m; Melodic Death Metal 160 m; Djent 130 m; Viking Metal 140 m; Stoner Metal 80 m; Oriental Metal 120 h; Nu Metal 100 m; Alternative Metal 110 m; Glam Metal 125 M; Hair Metal 125 M; Neoclassical Metal 160 n; Technical Death Metal 200 m; Brutal Death Metal 200 m; Grindcore 220 m; Funeral Doom 50 m; Atmospheric Black Metal 150 m; Pagan Metal 140 d; Post Metal 80 m; Math Metal 140 m; Metal 130 m; Turkish Metal 130 h; Türk Metal 130 h
pop: Pop 110 M; Dance Pop 120 M; Indie Pop 112 M; K Pop 120 M; J Pop 125 M; Bubblegum Pop 125 M; Teen Pop 120 M; Art Pop 105 d; Chamber Pop 100 M; Power Pop 130 M; Baroque Pop 100 M; Latin Pop 100 m; Turkish Pop 118 h; Türk Pop 118 h; Anadolu Pop 115 h; Europop 125 M; Schlager 120 M; Pop Ballad 70 M; City Pop 108 d; Sophisti Pop 100 d; Hyperpop 160 M; PC Music 160 M; Tropical Pop 105 M; Acoustic Pop 95 M; Folk Pop 100 M; Soft Pop 90 M; Afropop 105 M; Pop Reggae 90 M; Pop Soul 100 d; Adult Contemporary 90 M; Top 40 118 M; Radio Pop 115 M; Disco Pop 118 M; Pop Funk 110 d; Dark Pop 100 m; Alt Pop 105 m; Eurovision 120 M; Cantopop 100 M; Mandopop 95 M; Arab Pop 105 h; Arabic Pop 105 h; Persian Pop 105 h; Greek Pop 105 h; Italian Pop 100 M; French Pop 100 M; Spanish Pop 105 M; Russian Pop 110 m; Balkan Pop 115 h; Kurdish Pop 105 h; Azeri Pop 110 h; Bedroom Pop 100 M; Dream Pop 90 M
rnb: R and B 85 d; RnB 85 d; Contemporary R and B 80 d; Neo Soul 85 d; Soul 95 d; Motown 115 M; Gospel 100 M; Quiet Storm 70 d; New Jack Swing 100 d; Doo Wop 110 M; Northern Soul 130 M; Slow Jam 65 d; Alt R and B 75 m; Soul Jazz 100 d; Gospel Choir 90 M; Blue Eyed Soul 100 d; Philly Soul 105 d; Memphis Soul 95 d; Psychedelic Soul 100 d; Retro Soul 95 d; Smooth Soul 80 d; Love Songs 75 M; Slow Dance 70 M; Ballad 70 M; Power Ballad 70 M; Romantic 75 M; Aşk Şarkısı 75 M
funk: Funk 105 d; P Funk 100 d; Disco Funk 115 d; Boogie 112 d; Jazz Funk 110 d; Funk Soul 105 d; Go Go 100 d; Electro Funk 110 d; Afrofunk 110 d; Funk Pop 110 d; Minneapolis Sound 115 d; Funky 108 d; Slap Bass 105 d
disco: Disco 120 d; Euro Disco 125 M; Space Disco 118 d; Cosmic Disco 118 d; Philly Disco 118 d; Latin Disco 120 d; Boogie Disco 115 d
jazz: Jazz 120 d; Bebop 200 d; Swing 160 M; Big Band 150 M; Cool Jazz 110 d; Hard Bop 150 d; Modal Jazz 120 d; Free Jazz 140 d; Jazz Fusion 120 d; Latin Jazz 130 d; Gypsy Jazz 150 n; Dixieland 140 M; Ragtime 100 M; Vocal Jazz 90 d; Jazz Ballad 65 d; Jazz Blues 100 b; Bossa Jazz 100 d; Lounge Jazz 95 d; Trad Jazz 130 M; Contemporary Jazz 105 d; Jazz Pop 100 d; Orchestral Jazz 110 d; Third Stream 90 d; Avant Garde Jazz 130 d; Cabaret 110 M; Piano Jazz 100 d; Saxophone Jazz 95 d; Trumpet Jazz 110 d; Turkish Jazz 110 h; Anadolu Jazz 105 h; Mediterranean Jazz 105 h; Samba Jazz 120 d; Modern Jazz 115 d; Post Bop 150 d; Jazz Manouche 150 n; Stride Piano 140 M; West Coast Jazz 110 d
blues: Blues 90 b; Delta Blues 80 b; Chicago Blues 100 b; Electric Blues 100 b; Texas Blues 110 b; Jump Blues 150 b; Boogie Woogie 150 b; Soul Blues 85 b; Piano Blues 80 b; Country Blues 85 b; Acoustic Blues 85 b; Slow Blues 60 b; Rhythm and Blues 110 b; Memphis Blues 95 b; Hill Country Blues 90 b; British Blues 100 b; Swamp Blues 85 b; Harmonica Blues 90 b; Gospel Blues 85 b; Dark Blues 70 b
latin: Salsa 180 m; Bachata 130 m; Merengue 160 M; Cumbia 95 m; Reggaeton 94 m; Samba 100 M; Tango 120 n; Mambo 190 m; Cha Cha Cha 120 m; Rumba 100 m; Flamenco 120 p; Mariachi 120 M; Tejano 110 M; Vallenato 100 M; Salsa Romantica 85 m; Timba 90 m; Son Cubano 100 m; Bolero 70 m; Forro 130 M; Axe 120 M; Baile Funk 130 m; Pagode 100 M; Sertanejo 90 M; Dembow 120 m; Zouk 90 m; Kizomba 85 m; Cubaton 95 m; Latin 110 m; Latino 110 m; Bossa 120 d; Lambada 110 M; Candombe 110 m; Bomba 100 m; Plena 100 M; Guaracha 125 m; Conga 110 m; Latin Dance 120 m; Latin Rock 115 m; Norteno 120 M; Banda 115 M; Ranchera 90 M; Corrido 110 M; Mexican Folk 110 M; Andean Folk 90 q; Nueva Cancion 90 M; Fado 80 m; Pasodoble 120 m; Spanish Guitar 110 p; Flamenco Pop 110 p; Rumba Flamenca 115 p
reggae: Reggae 75 M; Roots Reggae 70 M; Dub 70 m; Ska 150 M; Rocksteady 80 M; Dancehall 100 m; Ragga 95 m; Reggae Fusion 85 M; Lovers Rock 70 M; Mento 110 M; Calypso 120 M; Soca 130 M; Reggae Rock 90 M; Two Tone 140 M; Third Wave Ska 160 M; Dub Reggae 70 m; Digital Dancehall 100 m; Island 95 M; Caribbean 100 M; Steelpan 115 M; Rasta 72 M; Jamaican 85 M; Reggae Pop 90 M
afro: Afrobeat 105 d; Afrobeats 100 m; Amapiano 112 m; Highlife 110 M; Soukous 120 M; Juju 100 M; Gqom 125 m; Kwaito 110 m; Mbalax 120 m; Makossa 110 M; Rai 110 h; Chaabi 105 h; Gnawa 100 h; Desert Blues 95 b; Kuduro 130 m; Coupe Decale 125 M; Azonto 105 m; Afro Soul 90 d; Afro Fusion 100 d; Bongo Flava 100 m; Benga 120 M; Afro Pop 105 M; African 105 q; Mbube 90 M; Marabi 110 M; Jit 115 M; Zouglou 110 M; Ndombolo 125 M; Taarab 100 h; Ethiopian Jazz 100 p; Afro Swing 100 m; Naija 100 m; Alte 100 d; Afro Trap 140 m; Afro Drill 140 m; Afro Gospel 100 M
mena: Arabic 100 h; Khaleeji 100 h; Dabke 120 h; Mizrahi 100 h; Persian Classical 70 h; Rebetiko 110 h; Greek Laiko 100 h; Balkan 130 h; Romani 140 n; Klezmer 130 n; Gypsy 140 n; Egyptian 100 h; Lebanese 105 h; Iraqi 100 h; Maqam 80 h; Oud 80 h; Middle Eastern 100 h; Oriental 100 h; Sufi 90 h; Mevlevi 70 h; Qawwali 100 h; Bellydance 105 h; Arabic Classical 80 h; Levantine 105 h; Berber 110 h; Andalusian 90 h; Persian Folk 100 h; Caucasian 130 h; Kurdish 110 h; Azeri 105 h; Armenian Folk 100 h; Georgian Folk 110 d; Balkan Brass 150 h; Sephardic 95 p; Hebrew Folk 110 n; Israeli Pop 110 h
turk: Arabesk 85 h; Türk Sanat Müziği 90 h; Sanat Müziği 90 h; Türk Halk Müziği 100 p; Halk Müziği 100 p; Türkü 95 p; Zeybek 80 h; Halay 120 h; Oyun Havası 130 h; Karadeniz Horon 150 d; Horon 150 d; Roman Havası 130 n; Fasıl 110 h; Mehter 110 h; İlahi 70 h; Kanto 110 n; Pop Arabesk 100 h; Fantezi 95 h; Özgün Müzik 90 p; Protest 100 p; Bağlama 95 p; Ege Zeybeği 90 h; Rumeli 130 n; Kürt Halayı 120 h; Kafkas 140 h; Tulum 150 d; Düğün 125 h; Uzun Hava 60 h; Bozlak 70 p; Türk Klasik 85 h; Osmanlı 90 h; Gazel 65 h; Damar 80 h; Karadeniz 140 d; Anadolu Halk 100 p; Bozkır 85 p; Hasret 80 p
indian: Bollywood 110 h; Bhangra 110 d; Indian Classical 80 h; Ghazal 70 h; Filmi 110 h; Sitar 80 h; Raga 70 h; Carnatic 90 h; Hindustani 80 h; Indian Pop 110 h; Indian Folk 105 d; Bhajan 80 q; Kirtan 85 q; Indian Fusion 100 h; Desi 105 h; Punjabi 110 d; Tamil Film 105 h; Telugu 105 h; Dhol 120 d; Garba 130 d; Pakistani Pop 105 h; Sufi Rock 110 h; Coke Studio 100 h; Raga Rock 105 h
asia: Gamelan 85 q; Japanese Folk 80 q; Enka 70 q; Chinese Traditional 85 q; Guzheng 80 q; Korean Ballad 72 M; Anime 130 M; Anime Opening 160 M; Visual Kei 150 m; Vocaloid 150 M; Idol Pop 140 M; Thai Pop 100 M; Mongolian Throat 70 q; Tibetan 60 q; Zen Garden 62 q; Oriental Pentatonic 85 q; Samurai 80 q; Ninja 100 q; Shamisen 120 q; Taiko 100 q; Koto 70 q; K Rock 125 m; J Rock 140 m; Chinese Pop 100 q
folk: Folk 100 M; Indie Folk 100 M; Neofolk 80 m; Celtic 110 d; Irish Folk 120 d; Scottish Folk 110 d; Nordic Folk 90 m; Medieval 90 d; Renaissance 80 d; Sea Shanty 120 d; Appalachian 120 M; Americana 95 M; Singer Songwriter 90 M; Acoustic 95 M; Folk Ballad 80 M; British Folk 105 d; Russian Folk 110 m; Slavic Folk 115 m; Polka 130 M; Oompah 120 M; Waltz 90 M; German Folk 110 M; Alpine 100 M; Yodel 110 M; Polish Folk 120 m; Ukrainian Folk 115 m; Bardcore 100 d; Tavern 115 d; Minstrel 105 d; Troubadour 90 d; Wassail 100 d; Pagan Folk 90 m; Dark Folk 80 m; Freak Folk 95 M; Chamber Folk 90 M; Hungarian 120 n; Romanian 130 n; Bulgarian Folk 130 d
country: Country 105 M; Bluegrass 140 M; Honky Tonk 130 M; Outlaw Country 115 M; Country Pop 105 M; Western Swing 150 M; Newgrass 130 M; Zydeco 120 M; Cajun 120 M; Western 110 M; Cowboy 100 M; Nashville 105 M; Texas Country 110 M; Red Dirt 105 M; Alt Country 100 M; Country Ballad 70 M; Southern Gospel 100 M; Rodeo 120 M; Hillbilly 130 M; Old Time 120 M; Roots 100 M; Truck Driving 110 M; Line Dance 120 M
classical: Classical 90 M; Romantic Classical 70 m; Baroque 100 m; Opera 70 m; Chamber Music 85 M; Piano Ballad 65 M; String Quartet 80 M; Symphony 90 m; Concerto 100 m; Sonata 100 M; Minuet 100 M; Waltz Classical 90 M; Nocturne 55 m; Etude 120 m; Requiem 55 m; Lullaby 60 M; Gregorian Chant 60 p; Hymn 70 M; Choral 70 M; Sacred 65 M; Harp 70 M; Harpsichord 100 m; Piano Solo 70 M; Piano Classical 80 m; Cello Solo 60 m; Violin Solo 90 m; Guitar Classical 90 p; Impressionist 75 l; Contemporary Classical 80 l; Modern Classical 80 l; Minimal Classical 90 M; Early Music 80 d; Madrigal 80 d; Lute 80 d; Organ Music 70 m; Church 65 M; Cathedral 60 m; Mozart 110 M; Beethoven 90 m; Bach 90 m; Chopin 70 m; Vivaldi 140 m; Tchaikovsky 100 m; Klasik 90 M; Klasik Müzik 90 M
orch: Orchestral 85 m; Epic Orchestral 90 m; Trailer Music 90 m; Film Score 80 m; Cinematic 85 m; Epic 90 m; Hybrid Orchestral 100 m; Heroic 100 M; Battle 120 m; War 110 m; Fantasy 90 d; Adventure 105 M; Western Score 100 M; Space Opera 90 l; Sci Fi 85 l; Superhero 110 M; Action 130 m; Chase 150 m; Thriller 100 m; Noir 85 d; Detective 90 d; Spy 120 d; Bond 110 m; Pirate 125 d; Medieval Battle 110 d; Viking 105 m; Dungeon 70 p; Boss Battle 140 m; Orchestral Pop 100 M; Movie 85 m; Soundtrack 85 m; Dramatic 80 m; Emotional 70 m; Inspirational 90 M; Motivational 110 M; Triumphant 100 M; Victory 110 M; Hero 100 M; March 110 M; Military 110 M; Patriotic 100 M; National Anthem 90 M; Anthem 100 M; Marş 110 M
chip: Chiptune 140 M; 8 Bit 140 M; 16 Bit 130 M; Video Game 120 M; Retro Game 125 M; Arcade 140 m; Bitpop 150 M; Game Boy 130 M; NES 135 M; SNES 125 M; Sega 140 m; Platformer 130 M; RPG 100 d; Tracker 140 m; Demoscene 150 m; Pixel 120 M; Lofi Game 90 d; Minecraft 70 q; Menu Music 90 M; Casino 110 M; Pinball 140 m; Space Invaders 130 m; Mario 140 M; Zelda 110 d; Retro 120 M; Electronic Game 130 m; Bitcore 160 m; Nintendo 125 M
dark: Horror 60 p; Suspense 70 m; Creepy 55 p; Haunted 60 p; Gothic 80 m; Dark 70 p; Dark Wave 100 m; Cold Wave 110 m; Witch House 70 p; Spooky 65 p; Halloween 90 m; Mystery 70 m; Occult 65 p; Evil 70 p; Nightmare 60 p; Psycho 100 p; Doom 60 m; Apocalyptic 70 p; Dystopian 75 p; Cyber Horror 90 p; Eerie 58 p; Sinister 65 p; Gloomy 62 m; Funeral 50 m; Melancholic 65 m; Sad 70 m; Depressive 60 m; Tragic 65 m; Korku 60 p; Gizemli 70 m
kids: Kids 110 M; Children 110 M; Nursery Rhyme 100 M; Cartoon 130 M; Playful 120 M; Funny 125 M; Circus 140 M; Carnival 130 M; Christmas 110 M; Holiday 110 M; Birthday 120 M; Wedding 105 M; Party 125 M; Celebration 120 M; Happy 120 M; Sunny 115 M; Cheerful 118 M; Cute 110 q; Fairy Tale 80 l; Magic 90 l; Disney 100 M; Musical 110 M; Broadway 115 M; Showtune 115 M; Vaudeville 130 M; Comedy 130 M; Silly 135 M; Toy 120 q; Music Box 70 q; Bayram 105 h; Kutlama 125 M; Doğum Günü 120 M; Düğün Müziği 125 h; Çocuk Şarkısı 110 M
"""

SR = 22050
NOTALAR = ["Do", "Do#", "Re", "Re#", "Mi", "Fa", "Fa#", "Sol", "Sol#", "La", "La#", "Si"]
_TRC = str.maketrans({"ç": "c", "ğ": "g", "ı": "i", "ö": "o", "ş": "s", "ü": "u", "â": "a", "î": "i", "û": "u"})
SC = {"M": [0, 2, 4, 5, 7, 9, 11], "m": [0, 2, 3, 5, 7, 8, 10], "d": [0, 2, 3, 5, 7, 9, 10], "p": [0, 1, 3, 5, 7, 8, 10],
      "l": [0, 2, 4, 6, 7, 9, 11], "x": [0, 2, 4, 5, 7, 9, 10], "h": [0, 1, 4, 5, 7, 8, 10], "n": [0, 2, 3, 5, 7, 8, 11],
      "b": [0, 3, 5, 6, 7, 10], "q": [0, 2, 4, 7, 9], "r": [0, 3, 5, 7, 10]}
SC_AD = {"M": "majör", "m": "minör", "d": "dorian", "p": "frig/uşşak", "l": "lidyen", "x": "miksolidyen", "h": "hicaz", "n": "nihavent",
         "b": "blues", "q": "majör pentatonik", "r": "minör pentatonik"}

# ---------------------------------------------------------------- ritim kalıpları (16'lık adımlar, 0..15)
DR = {
    "four": dict(k=[0, 4, 8, 12], s=[4, 12], o=[2, 6, 10, 14]),
    "disco": dict(k=[0, 4, 8, 12], s=[4, 12], o=[2, 6, 10, 14], h=[0, 4, 8, 12]),
    "rock": dict(k=[0, 8, 10], s=[4, 12], h=[0, 2, 4, 6, 8, 10, 12, 14]),
    "punk": dict(k=[0, 4, 8, 12], s=[2, 6, 10, 14], h=[0, 2, 4, 6, 8, 10, 12, 14]),
    "metal": dict(k=[0, 2, 4, 6, 8, 10, 12, 14], s=[4, 12], h=[0, 4, 8, 12]),
    "pop": dict(k=[0, 8], s=[4, 12], h=[0, 2, 4, 6, 8, 10, 12, 14]),
    "hiphop": dict(k=[0, 7, 10], s=[4, 12], h=[0, 2, 4, 6, 8, 10, 12, 14]),
    "trap": dict(k=[0, 10], s=[8], h=list(range(16))),
    "dnb": dict(k=[0, 10], s=[4, 12], h=[0, 2, 4, 6, 8, 10, 12, 14]),
    "dub": dict(k=[0], s=[8], h=[0, 2, 4, 6, 8, 10, 12, 14]),
    "reggae": dict(k=[8], s=[8], h=[0, 2, 4, 6, 8, 10, 12, 14]),
    "latin": dict(k=[0, 6, 8, 14], s=[4, 12], p=[0, 3, 6, 10, 12], h=[0, 2, 4, 6, 8, 10, 12, 14]),
    "afro": dict(k=[0, 6, 10], s=[4, 12], p=[2, 5, 8, 11, 14], h=[0, 2, 4, 6, 8, 10, 12, 14]),
    "shuffle": dict(k=[0, 8], s=[12], h=[0, 4, 6, 8, 12, 14]),
    "funk": dict(k=[0, 3, 6, 10], s=[4, 12], h=[0, 2, 3, 4, 6, 7, 8, 10, 11, 12, 14, 15]),
    "halk": dict(k=[0, 6, 8], s=[4, 12], p=[2, 10]),
    "break": dict(k=[0, 6, 10], s=[4, 12, 14], h=[0, 2, 4, 6, 8, 10, 12, 14]),
    "march": dict(k=[0, 8], s=[4, 12]),
    "chip": dict(k=[0, 8], s=[4, 12], h=[0, 2, 4, 6, 8, 10, 12, 14]),
    "oompah": dict(k=[0, 8], s=[4, 12]),
    "epic": dict(k=[0, 6, 8, 12], s=[8]),
    "none": dict(),
}

# ---------------------------------------------------------------- aileler (çalgı/ritim karakteri)
# dr ritim, ba bas, me ezgi, ins çalgı, pad pad çalgısı, ps pad stili, pr armoni, yo yoğunluk, ec yankı, sw swing
FAM = {
    "house": dict(dr="four", ba="offbeat", me="motif", ins="synth", pad="org", ps="stab", pr="pop", yo=1.0, ec=.15, sw=0),
    "techno": dict(dr="four", ba="offbeat", me="sparse", ins="synth", pad="saw", ps="sust", pr="drone", yo=1.0, ec=.25, sw=0),
    "hard": dict(dr="four", ba="eighth", me="arp", ins="synth", pad="saw", ps="off", pr="pop", yo=1.2, ec=.1, sw=0),
    "trance": dict(dr="four", ba="offbeat", me="arp", ins="synth", pad="keman", ps="sust", pr="pop", yo=1.0, ec=.35, sw=0),
    "edm": dict(dr="four", ba="offbeat", me="motif", ins="synth", pad="saw", ps="sust", pr="pop", yo=1.1, ec=.2, sw=0),
    "synthw": dict(dr="pop", ba="eighth", me="arp", ins="synth", pad="keman", ps="sust", pr="pop", yo=1.0, ec=.3, sw=0),
    "dnb": dict(dr="dnb", ba="sub", me="sparse", ins="synth", pad="sin", ps="sust", pr="pop", yo=1.0, ec=.2, sw=0),
    "bass": dict(dr="dub", ba="trap808", me="sparse", ins="synth", pad="saw", ps="sust", pr="two", yo=1.1, ec=.15, sw=0),
    "hiphop": dict(dr="hiphop", ba="trap808", me="sparse", ins="pluck", pad="sin", ps="sust", pr="two", yo=.9, ec=.1, sw=.06),
    "trap": dict(dr="trap", ba="trap808", me="sparse", ins="cing", pad="sin", ps="sust", pr="two", yo=1.0, ec=.25, sw=0),
    "lofi": dict(dr="hiphop", ba="root4", me="sparse", ins="piano", pad="sin", ps="sust", pr="jazz", yo=.7, ec=.25, sw=.15),
    "ambient": dict(dr="none", ba="sub", me="sparse", ins="flut", pad="keman", ps="sust", pr="drone", yo=.6, ec=.5, sw=0),
    "rock": dict(dr="rock", ba="eighth", me="riff", ins="gitar", pad="org", ps="off", pr="pop", yo=1.0, ec=.08, sw=0),
    "punk": dict(dr="punk", ba="eighth", me="riff", ins="gitar", pad="org", ps="off", pr="pop", yo=1.2, ec=.05, sw=0),
    "metal": dict(dr="metal", ba="eighth", me="riff", ins="synth", pad="saw", ps="off", pr="pop", yo=1.3, ec=0.0, sw=0),
    "pop": dict(dr="pop", ba="root4", me="motif", ins="piano", pad="keman", ps="sust", pr="pop", yo=1.0, ec=.15, sw=0),
    "rnb": dict(dr="hiphop", ba="sub", me="sparse", ins="piano", pad="sin", ps="sust", pr="jazz", yo=.8, ec=.2, sw=.1),
    "funk": dict(dr="funk", ba="funk", me="motif", ins="gitar", pad="org", ps="stab16", pr="two", yo=1.0, ec=.05, sw=.08),
    "disco": dict(dr="disco", ba="offbeat", me="motif", ins="keman", pad="org", ps="stab", pr="pop", yo=1.0, ec=.15, sw=0),
    "jazz": dict(dr="shuffle", ba="walk", me="motif", ins="piano", pad="sin", ps="sust", pr="jazz", yo=.9, ec=.15, sw=.25),
    "blues": dict(dr="shuffle", ba="walk", me="motif", ins="gitar", pad="org", ps="sust", pr="blues", yo=.9, ec=.15, sw=.22),
    "latin": dict(dr="latin", ba="tumbao", me="motif", ins="gitar", pad="brass", ps="stab", pr="pop", yo=1.0, ec=.1, sw=0),
    "reggae": dict(dr="reggae", ba="root4", me="sparse", ins="org", pad="org", ps="stab", pr="two", yo=.8, ec=.3, sw=.05),
    "afro": dict(dr="afro", ba="offbeat", me="motif", ins="gitar", pad="org", ps="stab", pr="two", yo=1.0, ec=.1, sw=0),
    "mena": dict(dr="halk", ba="drone", me="motif", ins="saz", pad="keman", ps="sust", pr="makam", yo=.9, ec=.25, sw=0),
    "turk": dict(dr="halk", ba="root4", me="motif", ins="saz", pad="keman", ps="sust", pr="makam", yo=1.0, ec=.15, sw=0),
    "indian": dict(dr="halk", ba="drone", me="motif", ins="saz", pad="org", ps="sust", pr="drone", yo=.9, ec=.3, sw=0),
    "asia": dict(dr="none", ba="sub", me="sparse", ins="cing", pad="flut", ps="sust", pr="drone", yo=.7, ec=.35, sw=0),
    "folk": dict(dr="oompah", ba="oompah", me="motif", ins="gitar", pad="org", ps="off", pr="pop", yo=.9, ec=.1, sw=0),
    "country": dict(dr="oompah", ba="oompah", me="motif", ins="gitar", pad="org", ps="off", pr="pop", yo=1.0, ec=.1, sw=0),
    "classical": dict(dr="none", ba="sub", me="motif", ins="keman", pad="keman", ps="sust", pr="pop", yo=.9, ec=.35, sw=0),
    "orch": dict(dr="epic", ba="sub", me="motif", ins="brass", pad="keman", ps="sust", pr="pop", yo=1.1, ec=.4, sw=0),
    "chip": dict(dr="chip", ba="root4", me="arp", ins="chip", pad="org", ps="off", pr="pop", yo=1.0, ec=0.0, sw=0),
    "dark": dict(dr="none", ba="sub", me="sparse", ins="cing", pad="saw", ps="sust", pr="drone", yo=.8, ec=.5, sw=0),
    "kids": dict(dr="march", ba="oompah", me="motif", ins="cing", pad="org", ps="off", pr="pop", yo=1.0, ec=.1, sw=0),
}

# ---------------------------------------------------------------- çalgılar: (tablo, atak, sönüm hızı, ses, oktav)
INS = {
    "piano": ("piano", .004, 2.6, .14, 5), "gitar": ("gitar", .003, 2.0, .15, 5), "saz": ("saz", .003, 2.4, .16, 5),
    "keman": ("keman", .07, 0.0, .11, 5), "flut": ("flut", .05, 0.0, .13, 5), "org": ("org", .01, 0.0, .10, 5),
    "synth": ("saw", .01, 0.0, .10, 5), "chip": ("sq", .003, 0.0, .07, 5), "zurna": ("zurna", .02, 0.0, .09, 5),
    "brass": ("brass", .04, 0.0, .10, 5), "cing": ("cing", .002, 3.5, .12, 5), "koro": ("koro", .1, 0.0, .10, 5),
    "cello": ("cello", .07, 0.0, .13, 4), "pluck": ("pluck", .003, 3.5, .14, 5), "tri": ("tri", .01, 0.0, .12, 5),
    "sin": ("sin", .02, 0.0, .12, 5), "saw": ("saw", .01, 0.0, .10, 5),
}
KELIME_INS = {"piyano": "piano", "piano": "piano", "gitar": "gitar", "guitar": "gitar", "keman": "keman", "violin": "keman", "flut": "flut",
              "flute": "flut", "ney": "flut", "org": "org", "organ": "org", "synth": "synth", "sentezleyici": "synth", "saz": "saz",
              "baglama": "saz", "ud": "saz", "tambur": "saz", "kanun": "saz", "sitar": "saz", "zurna": "zurna", "trompet": "brass",
              "brass": "brass", "bakir": "brass", "cello": "cello", "viyolonsel": "cello", "cello": "cello", "koro": "koro",
              "choir": "koro", "bell": "cing", "can": "cing", "ksilofon": "cing", "zil": "cing", "arp": "synth", "elektro": "synth"}
_TAB_AGIRLIK = {
    "sin": [1], "tri": [1, 0, -1 / 9, 0, 1 / 25], "saw": [1, 1 / 2, 1 / 3, 1 / 4, 1 / 5, 1 / 6], "sq": [1, 0, 1 / 3, 0, 1 / 5, 0, 1 / 7, 0, 1 / 9],
    "piano": [1, .6, .35, .2, .12, .07], "gitar": [1, .5, .7, .3, .2, .1, .05], "saz": [1, .8, .5, .55, .2, .3, .1],
    "keman": [1, .5, .33, .25, .2, .16, .14], "flut": [1, .2, .05], "org": [1, .8, 0, .6, 0, .4, 0, .3], "zurna": [1, .9, .8, .7, .6, .5, .4, .3],
    "brass": [1, .7, .6, .45, .3, .2, .1], "cing": [1, 0, .5, 0, .8, 0, .3], "koro": [1, .4, .15, .05], "cello": [1, .9, .6, .4, .3, .2, .1],
    "pluck": [1, .7, .5, .35, .25, .15], "bass": [1, .35, .15],
}
PROG = {
    "pop": ([[0, 4, 5, 3], [0, 5, 3, 4], [0, 3, 4, 3], [5, 3, 0, 4]], [[0, 5, 2, 6], [0, 3, 4, 0], [0, 6, 5, 6], [0, 5, 3, 4]]),
    "drone": ([[0, 0, 0, 0], [0, 0, 3, 0]], [[0, 0, 0, 0], [0, 0, 6, 0]]),
    "jazz": ([[1, 4, 0, 0], [0, 5, 1, 4], [2, 5, 1, 4]], [[1, 4, 0, 0], [0, 5, 1, 4], [2, 5, 1, 4]]),
    "blues": ([[0, 0, 0, 0, 3, 3, 0, 0, 4, 3, 0, 4]], [[0, 0, 0, 0, 3, 3, 0, 0, 4, 3, 0, 4]]),
    "two": ([[0, 4], [0, 6], [0, 3]], [[0, 6], [0, 3], [0, 5]]),
    "makam": ([[0, 0, 6, 0], [0, 3, 0, 0], [0, 6, 5, 0]], [[0, 0, 6, 0], [0, 3, 0, 0], [0, 6, 5, 0]]),
}

# ---------------------------------------------------------------- tür kataloğu
TAKMA = {"epik": "epic", "orkestra": "orchestral", "orkestral": "orchestral", "klasik": "classical", "elektronik": "electronic", "kafe": "cafe music",
         "savas": "war", "dugun": "düğün", "caz": "jazz", "kantri": "country", "balad": "ballad", "slow": "ballad", "film muzigi": "film score",
         "oyun muzigi": "video game", "ninni": "lullaby", "dini": "hymn", "komik": "comedy", "tekno": "techno", "dans": "dance", "parti": "party",
         "kulup": "club", "sakin muzik": "ambient", "rahatlatici": "relaxation", "uyku": "sleep music", "meditasyon": "meditation",
         "hareketli": "dance", "karanlik": "dark", "korkunc": "horror",
         "gizem": "mystery", "romantik": "romantic", "bayram": "bayram", "turku": "türkü", "halk": "halk müziği",
         "sanat muzigi": "sanat müziği", "pop muzik": "pop", "rap muzik": "rap", "metal muzik": "metal", "rok": "rock", "kafe muzik": "cafe music",
         "dugun halayi": "halay", "oyun havasi": "oyun havası", "cocuk": "children", "bebek": "lullaby", "dovus": "battle", "kahramanlik": "heroic",
         "uzay": "space ambient", "doga": "nature ambient", "okyanus": "nature ambient", "yagmur": "rainy day", "sahil": "beach"}


def tur_yukle():
    import re
    liste = {}
    for ln in TUR_KAYNAK.strip().splitlines():
        fam, rest = ln.split(":", 1)
        for p in rest.split(";"):
            m = re.match(r"^(.+?)\s+(\d{2,3})\s+([A-Za-z])$", p.strip())
            ad, bpm, kip = m.group(1).strip(), int(m.group(2)), m.group(3)
            liste[norm(ad)] = (ad, fam.strip(), bpm, kip)
    for t, h in TAKMA.items():
        if norm(h) in liste and norm(t) not in liste:
            liste[norm(t)] = liste[norm(h)]
    return liste


def norm(t):
    import re
    t = t.replace("İ", "i").replace("I", "ı").lower().translate(_TRC)
    t = t.replace("-", " ").replace("'", "").replace("’", "")
    t = re.sub(r"[^a-z0-9# ]+", " ", t)
    return " ".join(t.split())


TURLER = None


def turler():
    global TURLER
    if TURLER is None:
        TURLER = tur_yukle()
    return TURLER


def tur_bul(q):
    """Metinde geçen türleri (konum sırasıyla) döndürür: [(ad, fam, bpm, kip)]"""
    import re
    T = turler()
    bulunan, kapli = [], []
    for key in sorted(T, key=len, reverse=True):
        if len(key) < 2:
            continue
        ek = 0 if len(key) <= 3 else 2 if len(key) <= 5 else 3
        for m in re.finditer(r"(?<![a-z0-9#])" + re.escape(key) + r"[a-z]{0," + str(ek) + r"}(?![a-z0-9#])", q):
            a, b = m.span()
            if any(not (b <= x or a >= y) for x, y in kapli):
                continue
            kapli.append((a, b))
            bulunan.append((a, T[key]))
    bulunan.sort(key=lambda x: x[0])
    return [t for _, t in bulunan]


# ---------------------------------------------------------------- serbest metni anlama (tamamen yerel, dış servise gitmez)
RUHLAR = (
    (("huzun", "uzgun", "aglat", "melankol", "keder", "kederli", "duygusal", "acikli", "hasret", "ayrilik", "yas"), dict(kip="m", bpm=.85, yo=.85, ad="hüzünlü")),
    (("nese", "mutlu", "cosku", "keyif", "eglenceli", "enerjik", "canli", "sevinc"), dict(kip="M", bpm=1.1, yo=1.1, ad="neşeli/enerjik")),
    (("karanlik", "korkunc", "gizem", "ürpert", "urperti", "tekinsiz", "kabus"), dict(kip="p", bpm=.9, yo=.9, ad="karanlık", ins="cing")),
    (("epik", "destan", "kahraman", "savas", "zafer"), dict(kip="m", bpm=1.0, yo=1.25, ad="epik", ins="brass")),
    (("romantik", "ask sarkisi", "askim", "sevgili", "asik"), dict(kip="M", bpm=.85, yo=.8, ad="romantik", ins="piano")),
    (("huzur", "sakin", "rahat", "dinlendir", "uyku", "meditasyon"), dict(kip="q", bpm=.8, yo=.6, ad="sakin")),
    (("agresif", "sert", "ofkeli", "delirt", "cilgin"), dict(kip="m", bpm=1.15, yo=1.35, ad="agresif", ins="synth")),
    (("komik", "saka", "gulunc", "eglendir"), dict(kip="M", bpm=1.1, yo=1.0, ad="komik", ins="chip")),
)


def kelimeler_var(q, ks):
    """Anahtar sözcük bir kelimenin başında geçiyorsa (ekler serbest) doğrudur: 'uzun' kelimesi 'huzunlu'ya takılmaz."""
    import re
    return any(re.search(r"(?<![a-z0-9])" + re.escape(k.strip()) + (r"(?![a-z0-9])" if k.endswith(" ") else ""), q) for k in ks)


def calgi_bul(q):
    for k in q.split():
        for a, v in KELIME_INS.items():
            if k == a or (len(a) >= 4 and k.startswith(a)):
                return a, v
    return None


def anla(tarif, rng):
    """Serbest Türkçe tarifi bestelenecek parametrelere çevirir. (P, anladıklarım listesi)"""
    import re
    q = norm(tarif)
    T = turler()
    anlam = []
    P = dict(ses=100, sn=40, ec=None, davul=True, bas=True, mel=True, pad=True, solo=False, tohum=None)
    # --- tür(ler)
    bulunan = tur_bul(q)
    if bulunan:
        ana = bulunan[0]
        ritim = None
        for t in bulunan[1:]:
            if t[1] != ana[1]:
                ritim = t
                break
    elif q and (any(kelimeler_var(q, ks) for ks, _ in RUHLAR) or calgi_bul(q)):
        ana = T["pop"]
        ritim = None
        anlam.append("tür söylemedin, **Pop** tabanıyla başladım")
    else:
        ana = rng.choice(list(T.values()))
        ritim = None
        anlam.append(f"tür söylemedin, rastgele **{ana[0]}** seçtim")
    fam = FAM[ana[1]]
    P.update(ad=ana[0], bpm=ana[2], kip=ana[3], dr=fam["dr"], ba=fam["ba"], me=fam["me"], ins=fam["ins"], pad_ins=fam["pad"],
             ps=fam["ps"], pr=fam["pr"], yo=fam["yo"], ec0=fam["ec"], sw=fam["sw"], fam=ana[1])
    if bulunan:
        anlam.append(f"tür: **{ana[0]}**")
    if ritim:
        fr = FAM[ritim[1]]
        P["dr"], P["ba"] = fr["dr"], fr["ba"]
        P["bpm"] = int((P["bpm"] + ritim[2]) / 2)
        P["ad"] = f"{ana[0]} × {ritim[0]}"
        anlam.append(f"karışım: ritim ve bas **{ritim[0]}** tarzından")
    # --- ruh hali
    for ks, m in RUHLAR:
        if kelimeler_var(q, ks):
            if "kip" in m and P["kip"] in ("M", "m", "q", "r"):      # makam/dorian gibi özel gamlar ruh haliyle bozulmaz
                P["kip"] = m["kip"]
            P["bpm"] = int(P["bpm"] * m["bpm"])
            P["yo"] *= m["yo"]
            if "ins" in m and not calgi_bul(q):
                P["ins"] = m["ins"]
            anlam.append(f"hava: {m['ad']}")
    if kelimeler_var(q, ("cok hizli", "super hizli", "ucuk hizli")):
        P["bpm"] = int(P["bpm"] * 1.4)
        anlam.append("çok hızlı")
    elif kelimeler_var(q, ("hizli", "tempolu", "canli")):
        P["bpm"] = int(P["bpm"] * 1.2)
        anlam.append("hızlı")
    elif kelimeler_var(q, ("yavas", "agir", "nazik", "ahenkli")):
        P["bpm"] = int(P["bpm"] * .8)
        anlam.append("yavaş")
    # --- kip / makam / ton
    for ks, kip, ad in ((("hicaz",), "h", "hicaz"), (("ussak", "kurdi", "frig", "frigyen"), "p", "uşşak/frig"), (("nihavent", "armonik"), "n", "nihavent"),
                        (("dorian", "dorya"), "d", "dorian"), (("lidyen", "lydian"), "l", "lidyen"), (("miksolidyen", "mixolydian"), "x", "miksolidyen"),
                        (("blues gami", "blues scale"), "b", "blues"), (("pentatonik", "pentatonic"), "r", "pentatonik")):
        if kelimeler_var(q, ks):
            P["kip"] = kip
            anlam.append(f"makam/gam: {ad}")
            break
    kok = None
    m = re.search(r"(?<![a-z0-9])(do|re|mi|fa|sol|la|si|c|d|e|f|g|a|b)(#| diyez| bemol)?\s+(major|minor|maj|min)(?![a-z])", q)
    if m:
        taban = {"do": 0, "c": 0, "re": 2, "d": 2, "mi": 4, "e": 4, "fa": 5, "f": 5, "sol": 7, "g": 7, "la": 9, "a": 9, "si": 11, "b": 11}[m.group(1)]
        isr = m.group(2) or ""
        kok = (taban + (1 if "#" in isr or "diyez" in isr else -1 if "bemol" in isr else 0)) % 12
        P["kip"] = "M" if m.group(3).startswith("maj") else "m"
        anlam.append(f"ton: {NOTALAR[kok]} {SC_AD[P['kip']]}")
    else:
        if re.search(r"(?<![a-z])major(?![a-z])", q) or "majorde" in q:
            P["kip"] = "M"
        elif re.search(r"(?<![a-z])minor(?![a-z])", q):
            P["kip"] = "m"
    P["kok"] = kok
    # --- sayılar
    m = re.search(r"\b(\d{2,3})\s*(?:bpm|tempo|vurus)\b", q) or re.search(r"\b(?:bpm|tempo|hiz|vurus)\s*(?:[:=]\s*)?(\d{2,3})\b", q)
    if m:
        P["bpm"] = max(40, min(250, int(m.group(1))))
        anlam.append(f"tempo: **{P['bpm']} BPM**")
    m = re.search(r"\b(\d{1,2})(?:\s*(?:buçuk|bucuk))?\s*(?:dakika|dk)\b", q)
    s_m = re.search(r"\b(\d{1,3})\s*(?:saniye|sn|sec|saniyelik|snlik)\b", q)
    if s_m:
        P["sn"] = max(15, min(90, int(s_m.group(1))))
        anlam.append(f"süre: **{P['sn']} sn**")
    elif m:
        P["sn"] = max(15, min(90, int(m.group(1)) * 60 + (30 if "bucuk" in q else 0)))
        anlam.append(f"süre: **{P['sn']} sn** (en fazla 90)")
    elif kelimeler_var(q, ("uzun",)):
        P["sn"] = 75
        anlam.append("uzun (75 sn)")
    elif kelimeler_var(q, ("kisa",)):
        P["sn"] = 20
        anlam.append("kısa (20 sn)")
    m = (re.search(r"\b(?:ses(?: seviyesi| siddeti| yuksekligi| gucu)?|volume|vol|desibel)\s*(?:[:=]\s*)?(\d{1,6})\b", q)
         or re.search(r"\b(\d{1,6})\s*(?:ses|volume|vol|desibel|db)\b", q))
    if m:
        P["ses"] = max(1, min(10000, int(m.group(1))))
        anlam.append(f"ses seviyesi: **{P['ses']}**")
    elif kelimeler_var(q, ("maksimum ses", "cok yuksek ses", "patlat", "en yuksek ses", "sagir")):
        P["ses"] = 1500
        anlam.append("ses: çok yüksek (1500)")
    elif kelimeler_var(q, ("yuksek ses", "gur", "gurultulu")):
        P["ses"] = 300
        anlam.append("ses: yüksek (300)")
    elif kelimeler_var(q, ("kisik", "alcak ses", "sessiz")):
        P["ses"] = 30
        anlam.append("ses: kısık (30)")
    m = re.search(r"\btohum\s*(\d{1,9})\b", q)
    if m:
        P["tohum"] = int(m.group(1))
        anlam.append(f"tohum: {P['tohum']} (aynı tohum = aynı beste)")
    # --- çalgı
    cb = calgi_bul(q)
    if cb:
        P["ins"] = cb[1]
        anlam.append(f"çalgı: **{cb[0]}**")
    if kelimeler_var(q, ("8 bit", "8bit", "chiptune", "atari")):
        P["ins"] = "chip"
        anlam.append("çalgı: 8-bit")
    # --- yankı / davul / bas
    if kelimeler_var(q, ("yankisiz", "kuru ses")):
        P["ec"] = 0.0
        anlam.append("yankı yok")
    elif kelimeler_var(q, ("katedral", "salon", "cok yanki", "buyuk yanki")):
        P["ec"] = .9
        anlam.append("yankı: katedral")
    elif kelimeler_var(q, ("yanki", "reverb", "echo", "eko")):
        P["ec"] = .6
        anlam.append("yankı: bol")
    if kelimeler_var(q, ("davulsuz", "davul yok", "davul olmasin", "davul istemiyorum")):
        P["davul"] = False
        anlam.append("davul yok")
    elif kelimeler_var(q, ("bol davul", "davul agirlikli", "davullu")):
        P["yo"] *= 1.1
    if kelimeler_var(q, ("bassiz", "bas yok", "bas olmasin")):
        P["bas"] = False
        anlam.append("bas yok")
    if kelimeler_var(q, ("sadece", "solo", "yalniz")) and cb:
        P["solo"] = True
        P["davul"] = P["bas"] = False
        anlam.append("solo (davul ve bas yok)")
    P["bpm"] = max(40, min(250, P["bpm"]))
    if P["ps"] == "off" and P["ad"].lower().startswith(("lo",)):
        P["ps"] = "sust"
    return P, anlam


# ---------------------------------------------------------------- sentez
def beste(P):
    """Saf Python sentezleyici. (int16 PCM bayt, bilgi sözlüğü)"""
    import math, array
    seed = P["tohum"] if P.get("tohum") is not None else random.getrandbits(40)
    rng = random.Random(seed)
    kok = P["kok"] if P.get("kok") is not None else rng.randrange(0, 12)
    gam = SC[P["kip"]]
    L = len(gam)
    bpm = P["bpm"]
    beat = 60.0 / bpm
    bar = beat * 4
    adim = beat / 4
    pr = P["pr"]
    if pr == "blues":
        bars = max(12, int(round(P["sn"] / bar / 12)) * 12)
    else:
        bars = max(4, int(round(P["sn"] / bar / 4)) * 4)
    while bars * bar > 100 and bars > 4:
        bars -= 4 if pr != "blues" else 12
    n = int((bars * bar + 1.3) * SR)
    buf = array.array("f", [0.0]) * n
    TP = 2 * math.pi
    sw = P["sw"]
    modk = 0 if P["kip"] in ("M", "l", "x", "q") else 1
    prog = rng.choice(PROG[pr][modk])
    ins = INS[P["ins"]]
    padk = INS.get(P["pad_ins"], INS["org"])
    TAB = {}
    for ad, w in _TAB_AGIRLIK.items():
        t = [sum(a * math.sin((j + 1) * TP * i / 4096) for j, a in enumerate(w)) for i in range(4096)]
        z = max(abs(v) for v in t) or 1.0
        TAB[ad] = [v / z for v in t]

    def hz(m):
        return 440.0 * 2 ** ((m - 69) / 12.0)

    def mid(d, okt):
        o, i = divmod(d, L)
        return 12 * (okt + 1) + kok + gam[i] + 12 * o

    def nota(bas, sure, f, vol, tab, atak, sonum, son=0.1):
        i0 = int(bas * SR)
        if i0 >= n or sure <= 0:
            return
        tut = int(sure * SR)
        Lk = min(tut + int(son * SR), n - i0)
        t = TAB[tab]
        ad = f * 4096.0 / SR
        at = max(1, int(atak * SR))
        df = math.exp(-sonum / SR) if sonum else 1.0
        e = 1.0
        rl = max(1, Lk - tut)
        for k in range(Lk):
            if k < at:
                g = k / at
            elif k < tut:
                g = 1.0
            else:
                g = max(0.0, 1.0 - (k - tut) / rl)
            e *= df
            buf[i0 + k] += vol * g * e * t[int(ad * k) & 4095]

    def gurultu(bas, sure, vol, tiz):
        i0 = int(bas * SR)
        Lk = min(int(sure * SR), n - i0)
        onceki = 0.0
        hiz = 70 if tiz else 22
        for k in range(max(0, Lk)):
            r = rng.random() * 2 - 1
            x = (r - onceki) if tiz else r
            onceki = r
            buf[i0 + k] += vol * x * math.exp(-k / SR * hiz)

    def kick(bas, vol):
        i0 = int(bas * SR)
        Lk = min(int(0.28 * SR), n - i0)
        ph = 0.0
        for k in range(max(0, Lk)):
            tt = k / SR
            ph += TP * (45 + 90 * math.exp(-tt * 28)) / SR
            buf[i0 + k] += vol * math.sin(ph) * math.exp(-tt * 11)

    def klik(bas, vol):
        nota(bas, 0.03, 1700.0, vol, "sin", .001, 60.0, 0.02)

    # ---- ezgi motifleri
    def motif(adim_sayisi=16):
        m, d = [], rng.randrange(0, 5)
        for _ in range(adim_sayisi):
            if rng.random() < 0.28 and m:
                m.append(None)
                continue
            d = max(-2, min(L + 2, d + rng.choice([-2, -1, -1, 0, 1, 1, 2, 3 if rng.random() < .3 else 1])))
            m.append(d)
        return m
    A, B = motif(), motif()
    me = P["me"]
    yo = P["yo"]
    ezgi_ok = ins[4]
    drm = DR[P["dr"]] if P["davul"] else {}
    ba = P["ba"]
    ps = P["ps"]
    sw_gec = lambda s: adim * sw * 2 if (s % 4 == 2) else 0.0      # kayık (swing) 8'lik arka vuruşlar

    for b in range(bars):
        t0 = b * bar
        kd = prog[b % len(prog)]
        giris = b < 2 and bars >= 8 and P["fam"] not in ("ambient", "classical", "asia", "dark")
        # --- pad
        if P["pad"] and ps != "off":
            akor = [kd, kd + 2, kd + 4] + ([kd + 6] if pr == "jazz" or pr == "blues" else [])
            if ps == "sust":
                for d in akor:
                    nota(t0, bar * .98, hz(mid(d, 4)), (0.07 if not P["solo"] else 0.05) * yo / (1 + .0 * len(akor)), padk[0], .08, 0.0, .25)
            else:
                adimlar = [2, 6, 10, 14] if ps == "stab" else [3, 6, 10, 13]
                for s in adimlar:
                    for d in akor[:3]:
                        nota(t0 + s * adim + sw_gec(s), adim * 1.6, hz(mid(d, 4)), .05 * yo, padk[0], .004, 6.0, .05)
        # --- bas
        if P["bas"] and ba != "none":
            kb = hz(mid(kd, 2))
            if ba == "root4":
                bl = [(s, beat * .9, kd) for s in (0, 4, 8, 12)]
            elif ba == "eighth":
                bl = [(s, beat * .45, kd) for s in range(0, 16, 2)]
            elif ba == "offbeat":
                bl = [(s, beat * .42, kd) for s in (2, 6, 10, 14)]
            elif ba == "sub":
                bl = [(0, bar * .95, kd)]
            elif ba == "trap808":
                bl = [(0, beat * 2.4, kd), (10, beat * 1.2, kd)]
            elif ba == "walk":
                bl = [(0, beat * .95, kd), (4, beat * .95, kd + 2), (8, beat * .95, kd + 4), (12, beat * .95, kd + 3 if b % 2 else kd + 2)]
            elif ba == "oompah":
                bl = [(0, beat * .8, kd), (4, beat * .5, kd + 4), (8, beat * .8, kd), (12, beat * .5, kd + 4)]
            elif ba == "tumbao":
                bl = [(0, beat * .6, kd), (6, beat * .6, kd + 4), (8, beat * .6, kd), (14, beat * .5, kd + 4)]
            elif ba == "funk":
                bl = [(0, beat * .3, kd), (3, beat * .3, kd), (6, beat * .3, kd + 4), (10, beat * .3, kd), (12, beat * .3, kd + 4)]
            elif ba == "drone":
                bl = [(0, bar * .98, 0)]
            else:
                bl = []
            for s, ln, d in bl:
                nota(t0 + s * adim + sw_gec(s), ln, hz(mid(d, 2)), .21, "bass", .012, 0.0 if ba not in ("trap808",) else 1.1, .08)
        # --- ezgi
        if P["mel"] and me != "none" and not giris:
            if me == "motif":
                mt = A if (b // 2) % 2 == 0 else B
                for s in range(8):
                    d = mt[(b % 2) * 8 + s]
                    if d is None or (yo < .7 and s % 2 == 1):
                        continue
                    nota(t0 + s * 2 * adim + (adim * sw * 2 if s % 2 else 0), beat * .46, hz(mid(d, ezgi_ok)), ins[3] * (1.0 if not P["solo"] else 1.4), ins[0], ins[1], ins[2], .1)
            elif me == "sparse":
                rr = random.Random((b // 2) * 7919 + seed + kok)
                for _ in range(rr.choice([2, 3, 3, 4])):
                    s = rr.choice([0, 2, 4, 6, 8, 10, 12])
                    d = kd + rr.choice([0, 2, 4, 4, 5, 7])
                    nota(t0 + s * adim, beat * rr.choice([1.0, 1.5, 2.0]), hz(mid(d, ezgi_ok)), ins[3], ins[0], ins[1], ins[2] * .7, .15)
            elif me == "arp":
                kalip = [0, 2, 4, 7, 4, 2, 0, 2, 4, 7, 9, 7, 4, 2, 0, -3]
                for s in range(16):
                    if yo < .8 and s % 2:
                        continue
                    nota(t0 + s * adim, adim * .9, hz(mid(kd + kalip[s], ezgi_ok - 1 if s % 2 else ezgi_ok)), ins[3] * .8, ins[0], ins[1], max(ins[2], 5.0), .04)
            elif me == "riff":
                kalip = [0, 0, 4, 0, 2, 0, 4, 3]
                rr = random.Random(b // 2 * 31 + kok)
                for s in range(8):
                    if rr.random() < .15:
                        continue
                    nota(t0 + s * 2 * adim, beat * .42, hz(mid(kd + kalip[s], ezgi_ok - 1)), ins[3] * 1.15, ins[0], ins[1], max(ins[2], 2.0), .05)
        # --- davul
        if drm and not giris:
            v = min(1.4, yo)
            for s in drm.get("k", []):
                kick(t0 + s * adim + sw_gec(s), .5 * (1.0 if P["fam"] not in ("lofi",) else .7))
            for s in drm.get("s", []):
                gurultu(t0 + s * adim, .16, .2 * v, False)
            for s in drm.get("h", []):
                gurultu(t0 + s * adim + sw_gec(s), .04, .06 * (1.3 if s % 2 else 1.0), True)
            for s in drm.get("o", []):
                gurultu(t0 + s * adim, .12, .08, True)
            for s in drm.get("p", []):
                klik(t0 + s * adim, .08)
            if b % 4 == 3 and drm.get("s"):
                for s in (12, 13, 14, 15):
                    gurultu(t0 + s * adim, .08, .12 + .03 * (s - 12), False)
    # ---- yankı
    ec = P["ec"] if P.get("ec") is not None else P["ec0"]
    if ec > 0:
        d1 = int(beat * .75 * SR)
        fb = .25 + .45 * ec
        for k in range(d1, n):
            buf[k] += buf[k - d1] * fb
        if ec > .5:
            d2 = int(beat * 1.5 * SR)
            for k in range(d2, n):
                buf[k] += buf[k - d2] * .22
    # ---- ses seviyesi ve çıktı
    zirve = max(max(buf), -min(buf), 1e-6)
    g = 0.85 / zirve
    ses = P["ses"] / 100.0
    fade = int(1.3 * SR)
    pcm = array.array("h", [0]) * n
    tanh = math.tanh
    for k in range(n):
        v = buf[k] * g
        if ses <= 1.0:
            v *= ses
        else:
            v = tanh(v * ses)          # %100 üstü: giderek bozulan (distortion) yüksek ses
        if k > n - fade:
            v *= (n - k) / fade
        pcm[k] = int(max(-1.0, min(1.0, v)) * 32000)
    bilgi = {"tur": P["ad"], "bpm": bpm, "ton": f"{NOTALAR[kok]} {SC_AD[P['kip']]}", "sure": int(n / SR), "ses": P["ses"], "cal": P["ins"], "tohum": seed}
    return pcm.tobytes(), bilgi


FAM_AD = {"house": "House", "techno": "Techno/Endüstriyel", "hard": "Hardcore/Hardstyle", "trance": "Trance", "edm": "EDM/Dans", "synthw": "Synthwave/Retro",
          "dnb": "Drum & Bass/Garage", "bass": "Dubstep/Bass", "hiphop": "Hip Hop/Rap", "trap": "Trap/Phonk", "lofi": "Lofi/Chill", "ambient": "Ambient/Meditasyon",
          "rock": "Rock", "punk": "Punk", "metal": "Metal", "pop": "Pop", "rnb": "R&B/Soul", "funk": "Funk", "disco": "Disco", "jazz": "Caz", "blues": "Blues",
          "latin": "Latin", "reggae": "Reggae/Ska", "afro": "Afrika", "mena": "Orta Doğu/Balkan", "turk": "Türk Müziği", "indian": "Hint", "asia": "Uzak Doğu",
          "folk": "Folk", "country": "Country", "classical": "Klasik", "orch": "Orkestra/Film", "chip": "Oyun/8-bit", "dark": "Karanlık/Korku", "kids": "Çocuk/Eğlence"}
_KILIT = asyncio.Lock()
_SON = {}


async def mp3_yap(P):
    pcm, bilgi = await asyncio.to_thread(beste, P)
    p = await asyncio.create_subprocess_exec("ffmpeg", "-v", "error", "-f", "s16le", "-ar", str(SR), "-ac", "1", "-i", "-", "-b:a", "96k", "-f", "mp3", "-",
                                             stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
    mp3, hata = await asyncio.wait_for(p.communicate(pcm), 90)
    if p.returncode != 0 or not mp3:
        raise RuntimeError(hata.decode("utf-8", "ignore")[:200] or "ffmpeg hatası")
    return mp3, bilgi


TUR_SEC = ["Pop", "Rock", "Hip Hop", "Trap", "Lofi", "Arabesk", "Türkü", "Halay", "Türk Pop", "Anadolu Rock", "Jazz", "Blues", "Metal", "EDM", "House",
           "Techno", "Synthwave", "Epic", "Klasik", "Reggae", "Salsa", "Ambient", "Chiptune", "Horror", "Funk"]
HAVA_SEC = [("🎲 Otomatik", ""), ("😢 Hüzünlü", "hüzünlü"), ("😄 Neşeli", "neşeli"), ("🌑 Karanlık", "karanlık"), ("⚔️ Epik", "epik"), ("💕 Romantik", "romantik"),
            ("🍃 Sakin", "sakin"), ("😡 Agresif", "agresif"), ("🤡 Komik", "komik")]
CALGI_SEC = [("🎲 Otomatik", ""), ("🎹 Piyano", "piyano"), ("🎸 Gitar", "gitar"), ("🎻 Keman", "keman"), ("🪕 Saz", "saz"), ("🪈 Flüt / Ney", "flüt"), ("⛪ Org", "org"),
             ("🎛️ Synth", "synth"), ("🎺 Zurna", "zurna"), ("🎺 Trompet", "trompet"), ("🎻 Çello", "çello"), ("👾 8-bit", "8 bit"), ("🔔 Çan / Zil", "zil")]
SURELER = [20, 40, 60, 90]
SESLER = [50, 100, 300, 1000, 10000]
YANKILAR = [("türe göre", ""), ("bol", "yankılı"), ("yok", "yankısız")]


def oto_oku(P):
    """Panel durumunu serbest metne çevirir (aynı 'anla' motoru kullanılır)."""
    p = [P["tur"] or "", P["hava"], P["calgi"], f"{P['sure']} saniye", f"ses seviyesi {P['ses']}", YANKILAR[P["yanki"]][1]]
    if not P["davul"]:
        p.append("davulsuz")
    p.append(P["ek"])
    return " ".join(x for x in p if x)


class SerbestModal(discord.ui.Modal, title="Serbest yaz"):
    def __init__(self, panel):
        super().__init__()
        self.panel = panel
        self.ek = discord.ui.TextInput(label="Ek istekler (tempo, ton, tür karışımı...)", style=discord.TextStyle.paragraph, required=False, max_length=200,
                                       default=panel.st["ek"], placeholder="örn: 120 bpm, la minör, arabesk trap karışımı, tohum 5")
        self.add_item(self.ek)

    async def on_submit(self, it):
        self.panel.st["ek"] = str(self.ek.value).strip()
        await it.response.edit_message(embed=self.panel.embed(), view=self.panel)


class MuzikPanel(discord.ui.View):
    def __init__(self, cog, uid):
        super().__init__(timeout=600)
        self.cog, self.uid = cog, uid
        self.st = dict(tur="", hava="", calgi="", sure=40, ses=100, yanki=0, davul=True, ek="")
        s = discord.ui.Select(placeholder="🎼 Tür seç (boşsa rastgele)", options=[discord.SelectOption(label=t, value=t) for t in TUR_SEC], row=0)
        s.callback = self.sec_tur
        self.add_item(s)
        s = discord.ui.Select(placeholder="🎭 Hava seç", options=[discord.SelectOption(label=a, value=v or "-") for a, v in HAVA_SEC], row=1)
        s.callback = self.sec_hava
        self.add_item(s)
        s = discord.ui.Select(placeholder="🎻 Çalgı seç", options=[discord.SelectOption(label=a, value=v or "-") for a, v in CALGI_SEC], row=2)
        s.callback = self.sec_calgi
        self.add_item(s)
        self.guncelle()

    async def interaction_check(self, it):
        if it.user.id != self.uid:
            await it.response.send_message("❌ Bu paneli sadece açan kişi kullanabilir. Kendin için `td!muzikyap` yaz.", ephemeral=True)
            return False
        return True

    def embed(self):
        s = self.st
        e = discord.Embed(title="🎹 Müzik Stüdyosu", color=0xF1C40F,
                          description="Seçimlerini yap, sonra **🎹 BESTELE**'ye bas. Ne seçmezsen bot kendi karar verir.")
        e.add_field(name="Tür", value=s["tur"] or "🎲 rastgele")
        e.add_field(name="Hava", value=s["hava"] or "🎲 otomatik")
        e.add_field(name="Çalgı", value=s["calgi"] or "🎲 otomatik")
        e.add_field(name="Süre", value=f"{s['sure']} sn")
        e.add_field(name="Ses seviyesi", value=str(s["ses"]) + (" ⚠️" if s["ses"] > 500 else ""))
        e.add_field(name="Yankı / Davul", value=f"{YANKILAR[s['yanki']][0]} / {'var' if s['davul'] else 'yok'}")
        if s["ek"]:
            e.add_field(name="Serbest", value=s["ek"], inline=False)
        e.set_footer(text="Tempo, ton, tür karışımı için ✍️ Serbest yaz'ı kullan • 1000+ tür: td!muziktur")
        return e

    def guncelle(self):
        s = self.st
        self.btn_sure.label = f"Süre: {s['sure']} sn"
        self.btn_ses.label = f"Ses: {s['ses']}"
        self.btn_yanki.label = f"Yankı: {YANKILAR[s['yanki']][0]}"
        self.btn_davul.label = "Davul: var" if s["davul"] else "Davul: yok"
        self.btn_davul.style = discord.ButtonStyle.success if s["davul"] else discord.ButtonStyle.secondary

    async def yenile(self, it):
        self.guncelle()
        await it.response.edit_message(embed=self.embed(), view=self)

    async def sec_tur(self, it):
        self.st["tur"] = it.data["values"][0]
        await self.yenile(it)

    async def sec_hava(self, it):
        v = it.data["values"][0]
        self.st["hava"] = "" if v == "-" else v
        await self.yenile(it)

    async def sec_calgi(self, it):
        v = it.data["values"][0]
        self.st["calgi"] = "" if v == "-" else v
        await self.yenile(it)

    @discord.ui.button(emoji="⏱️", label="Süre", style=discord.ButtonStyle.secondary, row=3)
    async def btn_sure(self, it, b):
        self.st["sure"] = SURELER[(SURELER.index(self.st["sure"]) + 1) % len(SURELER)]
        await self.yenile(it)

    @discord.ui.button(emoji="🔊", label="Ses", style=discord.ButtonStyle.secondary, row=3)
    async def btn_ses(self, it, b):
        self.st["ses"] = SESLER[(SESLER.index(self.st["ses"]) + 1) % len(SESLER)]
        await self.yenile(it)

    @discord.ui.button(emoji="🌊", label="Yankı", style=discord.ButtonStyle.secondary, row=3)
    async def btn_yanki(self, it, b):
        self.st["yanki"] = (self.st["yanki"] + 1) % len(YANKILAR)
        await self.yenile(it)

    @discord.ui.button(emoji="🥁", label="Davul", style=discord.ButtonStyle.success, row=3)
    async def btn_davul(self, it, b):
        self.st["davul"] = not self.st["davul"]
        await self.yenile(it)

    @discord.ui.button(emoji="✍️", label="Serbest yaz", style=discord.ButtonStyle.primary, row=4)
    async def btn_serbest(self, it, b):
        await it.response.send_modal(SerbestModal(self))

    @discord.ui.button(emoji="🎲", label="Sıfırla", style=discord.ButtonStyle.secondary, row=4)
    async def btn_sifirla(self, it, b):
        self.st = dict(tur="", hava="", calgi="", sure=40, ses=100, yanki=0, davul=True, ek="")
        await self.yenile(it)

    @discord.ui.button(emoji="🎹", label="BESTELE", style=discord.ButtonStyle.danger, row=4)
    async def btn_bestele(self, it, b):
        await it.response.defer()
        P, anlam = anla(oto_oku(self.st), random.Random())
        await self.cog.uret(it.followup.send, it.user, it.guild, P, anlam)


class SonucView(discord.ui.View):
    def __init__(self, cog, uid, P, anlam, bilgi):
        super().__init__(timeout=900)
        self.cog, self.uid, self.P, self.anlam, self.b = cog, uid, P, anlam, bilgi

    async def interaction_check(self, it):
        if it.user.id != self.uid:
            await it.response.send_message("❌ Bu besteyi isteyen kişi değiştirebilir. Kendin için `td!muzikyap` yaz.", ephemeral=True)
            return False
        return True

    async def tekrar(self, it, P2, anlam):
        await it.response.defer()
        await self.cog.uret(it.followup.send, it.user, it.guild, P2, anlam)

    @discord.ui.button(emoji="🔄", label="Yeniden besteler", style=discord.ButtonStyle.primary)
    async def yeniden(self, it, b):
        P2 = dict(self.P)
        P2["tohum"] = None
        await self.tekrar(it, P2, self.anlam)

    @discord.ui.button(emoji="🔊", label="Sesi ×3", style=discord.ButtonStyle.secondary)
    async def ses_art(self, it, b):
        P2 = dict(self.P)
        P2["tohum"], P2["ses"] = self.b["tohum"], min(10000, self.b["ses"] * 3)
        await self.tekrar(it, P2, self.anlam + [f"aynı beste, ses {P2['ses']}"])

    @discord.ui.button(emoji="🔉", label="Sesi ÷3", style=discord.ButtonStyle.secondary)
    async def ses_azal(self, it, b):
        P2 = dict(self.P)
        P2["tohum"], P2["ses"] = self.b["tohum"], max(5, self.b["ses"] // 3)
        await self.tekrar(it, P2, self.anlam + [f"aynı beste, ses {P2['ses']}"])

    @discord.ui.button(emoji="🎛️", label="Stüdyo", style=discord.ButtonStyle.secondary)
    async def studyo(self, it, b):
        v = MuzikPanel(self.cog, self.uid)
        await it.response.send_message(embed=v.embed(), view=v)


class V63Cog(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    async def ultra_mu(self, kisi, guild):
        if await self.bot.is_owner(kisi):
            return True
        v20 = sys.modules.get("v20")
        return v20 is not None and v20.kademe_al(guild.id, kisi.id) == 3

    async def uret(self, send, kisi, guild, P, anlam):
        if not await self.ultra_mu(kisi, guild):
            return await send("👑 Müzik bestelemek sadece **Ultra PREMIUM** üyelere özel! Almak için `td!premiumsatinal ultra`")
        bekle = 60 if P["sn"] <= 60 else 120
        kalan = bekle - (time.time() - _SON.get(kisi.id, 0))
        if kalan > 0 and not await self.bot.is_owner(kisi):
            return await send(f"⏳ Besteciyim ama dinlenmem lazım, **{int(kalan)} sn** sonra tekrar iste.")
        if _KILIT.locked():
            return await send("🎹 Şu an başka bir şarkı yazıyorum, birazdan tekrar dene.")
        async with _KILIT:
            _SON[kisi.id] = time.time()
            durum = await send(f"🎹 **{P['ad']}** besteliyorum, {10 if P['sn'] <= 40 else 25}-{25 if P['sn'] <= 40 else 60} saniye sürer...")
            try:
                mp3, b = await mp3_yap(P)
                e = discord.Embed(title=f"🎵 {b['tur']}", color=0xF1C40F)
                e.description = "🧠 **Anladıklarım:** " + (" • ".join(anlam) if anlam else "tarif vermedin, kendi kafama göre besteledim")
                e.add_field(name="Tempo", value=f"{b['bpm']} BPM")
                e.add_field(name="Ton / Gam", value=b["ton"])
                e.add_field(name="Süre", value=f"{b['sure']} sn")
                e.add_field(name="Ses seviyesi", value=str(b["ses"]))
                e.add_field(name="Çalgı", value=b["cal"])
                if b["ses"] > 500:
                    e.add_field(name="⚠️ Uyarı", value="Ses seviyesi çok yüksek, kulaklıkla dinleme!", inline=False)
                e.set_footer(text="1000+ tür: td!muziktur • düğmelerle sesi değiştir ya da yeniden beste yaptır")
                await send(embed=e, file=discord.File(io.BytesIO(mp3), filename="beste.mp3"), view=SonucView(self, kisi.id, P, anlam, b))
            except Exception as ex:
                _SON.pop(kisi.id, None)
                print(f"v63 müzik hatası: {ex!r}")
                await send("❌ Bu sefer beste olmadı, tekrar dene.")
            finally:
                try:
                    await durum.delete()
                except Exception:
                    pass

    @commands.command(name="muzikyap", aliases=["muzikuret", "besteyap", "bestele", "studyo"], usage="[ne istediğini anlat]")
    @commands.guild_only()
    async def muzikyap(self, ctx, *, tarif: str = ""):
        """👑 (Sadece Ultra) Müzik stüdyosu: düğmelerle ya da yazarak bota müzik yaptır. Örnek: td!muzikyap hüzünlü arabesk keman 60 saniye ses 200"""
        if not await self.ultra_mu(ctx.author, ctx.guild):
            return await ctx.send("👑 Müzik bestelemek sadece **Ultra PREMIUM** üyelere özel! Almak için `td!premiumsatinal ultra`")
        if not tarif.strip():
            v = MuzikPanel(self, ctx.author.id)
            return await ctx.send(embed=v.embed(), view=v)
        P, anlam = anla(tarif, random.Random())
        await self.uret(ctx.send, ctx.author, ctx.guild, P, anlam)

    @commands.command(name="muziktur", aliases=["muzikturleri", "turler"], usage="[aranacak kelime]")
    async def muziktur(self, ctx, *, ara: str = ""):
        """Botun bestelediği müzik türleri ve ne söyleyebileceğin"""
        T = turler()
        if ara.strip():
            a = norm(ara)
            bul = sorted({v[0] for k, v in T.items() if a in k})
            if not bul:
                return await ctx.send(f"❌ **{ara}** adında tür yok. Ama `td!muzikyap` ne yazarsan anlamaya çalışır.")
            return await ctx.send(f"🔎 **{len(bul)}** tür bulundu: " + ", ".join(bul[:70]) + (" ..." if len(bul) > 70 else ""))
        aileler = {}
        for ad, fam, _, _ in {v[0]: v for v in T.values()}.values():
            aileler.setdefault(fam, []).append(ad)
        toplam = sum(len(v) for v in aileler.values())
        e = discord.Embed(title=f"🎼 {toplam} müzik türü", color=0xF1C40F,
                          description="`td!muzikyap <istediğin>` yaz, bot anlayıp kendi koduyla besteler (Ultra). Dış yapay zeka kullanmaz.\n"
                                      "Söyleyebileceklerin: **tür** (karışım da olur: *arabesk trap*), **hava** (hüzünlü, neşeli, epik...), "
                                      "**tempo** (`120 bpm`), **süre** (`60 saniye`, en fazla 90), **ton** (`la minör`), **makam** (hicaz, uşşak...), "
                                      "**çalgı** (piyano, gitar, keman, saz, flüt, org...), **ses** (`ses seviyesi 300`, 10000'e kadar), "
                                      "**yankılı**, **davulsuz**, **tohum 5**")
        for fam, adlar in sorted(aileler.items(), key=lambda x: -len(x[1]))[:24]:
            e.add_field(name=f"{FAM_AD.get(fam, fam)} ({len(adlar)})", value=", ".join(random.sample(adlar, min(3, len(adlar)))), inline=True)
        e.set_footer(text="Bir türü aramak için: td!muziktur trap")
        await ctx.send(embed=e)


async def kur(bot, g):
    await bot.add_cog(V63Cog(bot))
