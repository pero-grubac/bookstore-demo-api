"""The demo catalog and orders: public-domain classics, world and Serbian.

The descriptions and bios are written for this project. The ISBNs are made
up (with valid check digits); they do not identify real editions.
"""

CATEGORIES = [
    "Classics",
    "Romance",
    "Crime & Mystery",
    "Drama & Comedy",
    "Poetry",
    "Russian Literature",
    "Serbian Literature",
    "Short Stories",
    "Gothic & Horror",
    "Adventure",
]

AUTHORS = {
    "Jane Austen": (
        "English novelist (1775–1817) of courtship, money and manners among "
        "the country gentry."
    ),
    "Charles Dickens": (
        "English novelist (1812–1870) who wrote about Victorian London, its "
        "poor and its institutions."
    ),
    "Leo Tolstoy": (
        "Russian novelist (1828–1910), author of two of the longest and most "
        "admired novels of the 19th century."
    ),
    "Fyodor Dostoevsky": (
        "Russian novelist (1821–1881) of guilt, faith and freedom, set mostly "
        "in St Petersburg."
    ),
    "Mark Twain": (
        "American writer and humorist (1835–1910), the pen name of Samuel "
        "Clemens, who grew up on the Mississippi."
    ),
    "Arthur Conan Doyle": (
        "Scottish writer and physician (1859–1930), creator of Sherlock "
        "Holmes and Dr Watson."
    ),
    "Edgar Allan Poe": (
        "American poet, critic and short-story writer (1809–1849), a master "
        "of the macabre and an early writer of detective fiction."
    ),
    "Oscar Wilde": (
        "Irish playwright, novelist and wit (1854–1900), famous for his "
        "society comedies."
    ),
    "Franz Kafka": (
        "Prague-born writer (1883–1924) in German, whose name became an "
        "adjective for nightmarish bureaucracy."
    ),
    "Branislav Nušić": (
        "Serbian playwright and satirist (1864–1938), whose comedies are "
        "still staged across the region."
    ),
    "Stevan Sremac": (
        "Serbian realist writer (1855–1906) and humorist of small-town life "
        "in Niš and Vojvodina."
    ),
    "Borisav Stanković": (
        "Serbian writer (1876–1927) from Vranje, who wrote about its old "
        "families, passions and decline."
    ),
    "Laza Lazarević": (
        "Serbian writer and physician (1851–1891), a master of the "
        "psychological short story."
    ),
    "Petar II Petrović Njegoš": (
        "Prince-Bishop of Montenegro (1813–1851), poet and philosopher."
    ),
}

# title, author, year first published (or staged), price, categories, description
BOOKS = [
    (
        "Pride and Prejudice",
        "Jane Austen",
        1813,
        "9.99",
        ["Classics", "Romance"],
        "Elizabeth Bennet and Mr Darcy misjudge each other across the drawing "
        "rooms of Regency England.",
    ),
    (
        "Emma",
        "Jane Austen",
        1815,
        "8.99",
        ["Classics", "Romance"],
        "A confident young matchmaker meddles in her neighbours' love lives "
        "and misreads her own.",
    ),
    (
        "Persuasion",
        "Jane Austen",
        1817,
        "7.99",
        ["Classics", "Romance"],
        "Years after being persuaded to refuse him, Anne Elliot meets "
        "Captain Wentworth again.",
    ),
    (
        "Great Expectations",
        "Charles Dickens",
        1861,
        "11.99",
        ["Classics"],
        "The orphan Pip receives a fortune from an unknown benefactor and "
        "learns what it costs.",
    ),
    (
        "A Tale of Two Cities",
        "Charles Dickens",
        1859,
        "10.99",
        ["Classics"],
        "London and Paris before and during the French Revolution, and a "
        "sacrifice that links them.",
    ),
    (
        "Oliver Twist",
        "Charles Dickens",
        1838,
        "9.49",
        ["Classics", "Crime & Mystery"],
        "An orphan escapes the workhouse and falls in with Fagin's gang of "
        "young thieves in London.",
    ),
    (
        "A Christmas Carol",
        "Charles Dickens",
        1843,
        "6.99",
        ["Classics"],
        "Three spirits visit the miser Ebenezer Scrooge on Christmas Eve.",
    ),
    (
        "War and Peace",
        "Leo Tolstoy",
        1869,
        "19.99",
        ["Classics", "Russian Literature"],
        "Russian families live through the Napoleonic Wars, from Austerlitz "
        "to the burning of Moscow.",
    ),
    (
        "Anna Karenina",
        "Leo Tolstoy",
        1878,
        "15.99",
        ["Classics", "Russian Literature", "Romance"],
        "A married woman's love affair with an officer, set against Levin's "
        "search for a meaningful life.",
    ),
    (
        "Crime and Punishment",
        "Fyodor Dostoevsky",
        1866,
        "12.99",
        ["Classics", "Russian Literature", "Crime & Mystery"],
        "A poor former student in St Petersburg commits a murder and is "
        "undone by his conscience.",
    ),
    (
        "The Brothers Karamazov",
        "Fyodor Dostoevsky",
        1880,
        "16.99",
        ["Classics", "Russian Literature", "Crime & Mystery"],
        "Three brothers, their father's murder, and arguments about faith, "
        "doubt and freedom.",
    ),
    (
        "The Idiot",
        "Fyodor Dostoevsky",
        1869,
        "13.49",
        ["Classics", "Russian Literature"],
        "The kind and trusting Prince Myshkin returns to Russia and is drawn "
        "into its society's passions.",
    ),
    (
        "Adventures of Huckleberry Finn",
        "Mark Twain",
        1884,
        "9.99",
        ["Classics", "Adventure"],
        "Huck and Jim, who has escaped slavery, travel down the Mississippi "
        "on a raft.",
    ),
    (
        "The Adventures of Tom Sawyer",
        "Mark Twain",
        1876,
        "8.49",
        ["Classics", "Adventure"],
        "Boyhood in a Mississippi river town, from whitewashing a fence to a "
        "hunt for buried treasure.",
    ),
    (
        "The Hound of the Baskervilles",
        "Arthur Conan Doyle",
        1902,
        "8.99",
        ["Crime & Mystery", "Gothic & Horror"],
        "Sherlock Holmes investigates the legend of a spectral hound on " "Dartmoor.",
    ),
    (
        "A Study in Scarlet",
        "Arthur Conan Doyle",
        1887,
        "7.49",
        ["Crime & Mystery"],
        "Holmes and Dr Watson meet, share rooms in Baker Street and take on "
        "their first case together.",
    ),
    (
        "The Adventures of Sherlock Holmes",
        "Arthur Conan Doyle",
        1892,
        "10.49",
        ["Crime & Mystery", "Short Stories"],
        "Twelve cases of Holmes and Watson, from A Scandal in Bohemia to The "
        "Copper Beeches.",
    ),
    (
        "The Raven and Other Poems",
        "Edgar Allan Poe",
        1845,
        "6.99",
        ["Poetry"],
        "Poe's poems, opening with the midnight visitor who answers every "
        "question with one word.",
    ),
    (
        "Tales of the Grotesque and Arabesque",
        "Edgar Allan Poe",
        1840,
        "9.99",
        ["Gothic & Horror", "Short Stories"],
        "Poe's first collection of short fiction, including The Fall of the "
        "House of Usher.",
    ),
    (
        "The Narrative of Arthur Gordon Pym",
        "Edgar Allan Poe",
        1838,
        "8.99",
        ["Adventure", "Gothic & Horror"],
        "Poe's only complete novel: a stowaway's voyage that ends in the "
        "unknown south.",
    ),
    (
        "The Picture of Dorian Gray",
        "Oscar Wilde",
        1890,
        "9.49",
        ["Classics", "Gothic & Horror"],
        "A young man stays beautiful while his portrait ages and shows every "
        "sin he commits.",
    ),
    (
        "The Importance of Being Earnest",
        "Oscar Wilde",
        1895,
        "6.99",
        ["Drama & Comedy"],
        "A comedy of double lives and invented relatives, in which a name "
        "matters a great deal.",
    ),
    (
        "The Metamorphosis",
        "Franz Kafka",
        1915,
        "7.99",
        ["Classics"],
        "Gregor Samsa wakes up transformed into a monstrous insect, and his "
        "family must live with it.",
    ),
    (
        "The Trial",
        "Franz Kafka",
        1925,
        "10.99",
        ["Classics"],
        "Josef K. is arrested and tried by a court that never tells him what "
        "he is accused of.",
    ),
    (
        "The Castle",
        "Franz Kafka",
        1926,
        "11.49",
        ["Classics"],
        "A land surveyor tries again and again to reach the officials of the "
        "castle that rules a village.",
    ),
    (
        "Gospođa ministarka",
        "Branislav Nušić",
        1929,
        "8.99",
        ["Drama & Comedy", "Serbian Literature"],
        "When her husband becomes a minister, Živka sets out to remake her "
        "family and its place in society.",
    ),
    (
        "Sumnjivo lice",
        "Branislav Nušić",
        1923,
        "7.49",
        ["Drama & Comedy", "Serbian Literature"],
        "A small-town police office in a panic over a suspicious person who "
        "could be anyone.",
    ),
    (
        "Narodni poslanik",
        "Branislav Nušić",
        1896,
        "7.99",
        ["Drama & Comedy", "Serbian Literature"],
        "An election in a small town, and candidates who will promise "
        "anything for a seat.",
    ),
    (
        "Zona Zamfirova",
        "Stevan Sremac",
        1906,
        "9.49",
        ["Serbian Literature", "Romance"],
        "In old Niš, a rich merchant's daughter and a young goldsmith fall in "
        "love across class lines.",
    ),
    (
        "Pop Ćira i pop Spira",
        "Stevan Sremac",
        1898,
        "10.49",
        ["Serbian Literature", "Classics"],
        "Two village priests and their wives feud over a match for their "
        "daughters, in a comic novel.",
    ),
    (
        "Ivkova slava",
        "Stevan Sremac",
        1895,
        "7.99",
        ["Serbian Literature"],
        "A family saint's day in Niš turns into a celebration that goes on "
        "for days.",
    ),
    (
        "Nečista krv",
        "Borisav Stanković",
        1910,
        "12.49",
        ["Serbian Literature", "Classics"],
        "In Vranje, the beautiful Sofka pays for the decline of her old and "
        "proud family.",
    ),
    (
        "Koštana",
        "Borisav Stanković",
        1902,
        "7.49",
        ["Serbian Literature", "Drama & Comedy"],
        "A play about a singer in Vranje whose songs stir up longing in the "
        "whole town.",
    ),
    (
        "Prvi put s ocem na jutrenje",
        "Laza Lazarević",
        1879,
        "6.99",
        ["Serbian Literature", "Short Stories"],
        "A son remembers the night his father, ruined by gambling, took him "
        "to morning church.",
    ),
    (
        "Sve će to narod pozlatiti",
        "Laza Lazarević",
        1882,
        "6.99",
        ["Serbian Literature", "Short Stories"],
        "A soldier comes home from war crippled and finds that the promised "
        "gratitude never arrives.",
    ),
    (
        "Gorski vijenac",
        "Petar II Petrović Njegoš",
        1847,
        "11.99",
        ["Serbian Literature", "Poetry"],
        "A verse drama set in Montenegro at the start of the 18th century, "
        "and a cornerstone of the region's literature.",
    ),
    (
        "Luča mikrokozma",
        "Petar II Petrović Njegoš",
        1845,
        "9.99",
        ["Poetry", "Serbian Literature"],
        "A philosophical poem about the fall of man and the soul's longing "
        "for light.",
    ),
]

# Orders, oldest first. Ages are counted back from the moment of the seed:
# customer number (1-5), age (days, hours), final status, [(title, quantity)].
ORDERS = [
    (5, (28, 3), "shipped", [("War and Peace", 1), ("Anna Karenina", 1)]),
    (2, (25, 6), "shipped", [("The Hound of the Baskervilles", 2)]),
    (
        1,
        (20, 2),
        "shipped",
        [("Pride and Prejudice", 1), ("Gospođa ministarka", 1), ("Emma", 1)],
    ),
    (4, (15, 9), "shipped", [("The Trial", 1), ("The Metamorphosis", 1)]),
    (1, (12, 4), "cancelled", [("Crime and Punishment", 1)]),
    (3, (9, 7), "cancelled", [("Zona Zamfirova", 2)]),
    (5, (7, 1), "paid", [("Gorski vijenac", 1), ("Nečista krv", 1)]),
    (
        1,
        (6, 5),
        "paid",
        [("The Picture of Dorian Gray", 1), ("A Christmas Carol", 2)],
    ),
    (3, (4, 8), "paid", [("Adventures of Huckleberry Finn", 1)]),
    (2, (2, 2), "pending", [("Sumnjivo lice", 1), ("The Idiot", 1)]),
    (1, (1, 3), "pending", [("Great Expectations", 1), ("Koštana", 1)]),
    (4, (0, 3), "pending", [("The Raven and Other Poems", 1)]),
]
