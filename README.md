# CircleSuggest

A Python and NetworkX tool that suggests accounts to follow in a social network by looking at follow patterns, shared interests and community structure. It also explains every suggestion it makes.

I built this by bringing together ideas from several projects in my CIS 400 class (Principles of Social Media and Data Mining), including graph analysis, community detection and recommendations, and combining them into one project of my own with a new dataset.

Each suggestion is scored on how many accounts you both follow, how many interests you share, and whether you're in the same community. The program then explains each pick in plain English and draws the network with communities colored in.

## What it does

1. Reads the users and their interests from `nodes.csv`, and who follows whom from `edges.csv`
2. Builds a directed graph where an arrow from A to B means A follows B
3. Detects communities of users who mostly follow each other
4. For each selected user, scores every account they don't already follow
5. Drops anyone with a score of 0 and ranks the rest
6. Explains each suggestion in plain English
7. Draws the full network with each community in its own color

## How to run it

Install the libraries with `pip install networkx matplotlib`, then run `python circle_suggest.py` in the same folder as the CSV files.
