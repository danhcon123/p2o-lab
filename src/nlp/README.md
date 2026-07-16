# Create bag of words
usage: python.exe -m nlp.bow [-h] [--rows ROWS] [--language {english,german}] [--tokenizer TOKENIZER]
                             [--stopwords] [--normalize {stem,lem,none}]
                             [--documentcolumnname DOCUMENTCOLUMNNAME]
                             [--type {matrix,vocabulary,cooccurrence,tfidf}] [--outfile OUTFILE]
                             filename

Bag-of-Words CLI utility

positional arguments:
  filename              CSV file (semicolon-separated)

options:
  -h, --help            show this help message and exit
  --rows, -r ROWS       Max rows to print
  --language, -L {english,german}
  --tokenizer, -t TOKENIZER
                        Regex for tokenization
  --stopwords, -s       Enable stopword removal
  --normalize, -n {stem,lem,none}
  --documentcolumnname, -d DOCUMENTCOLUMNNAME
                        Name of text Column
  --type, -T {matrix,vocabulary,cooccurrence,tfidf}
                        (repeatable) types of output
  --outfile, -o OUTFILE
                        basename of outfile (stdout if ommitted)
                        
``` ps1
python -m nlp.bow .\tests\hazop\causes.txt -r 10 -T vocabulary -T matrix -d Causes -s -n stem 
```
# Train Classifier
usage: python.exe -m nlp.trainbow [-h] [--language {english,german}] [--tokenizer TOKENIZER] [--stopwords]
                                  [--normalize {stem,lem,none}] [--documentcolumnname DOCUMENTCOLUMNNAME]
                                  [--labelcolumnname LABELCOLUMNNAME] [--split SPLIT]
                                  [--randomseed RANDOMSEED] [--outfile OUTFILE]
                                  filename

Bag-of-Words CLI utility

positional arguments:
  filename              CSV file (semicolon-separated)

options:
  -h, --help            show this help message and exit
  --language, -L {english,german}
  --tokenizer, -t TOKENIZER
                        Regex for tokenization
  --stopwords, -s       Enable stopword removal
  --normalize, -n {stem,lem,none}
  --documentcolumnname, -d DOCUMENTCOLUMNNAME
                        Name of document column
  --labelcolumnname, -l LABELCOLUMNNAME
                        Name of label column
  --split, -S SPLIT     split training/test, default = 0.25
  --randomseed, -R RANDOMSEED
                        random seed, default = 42
  --outfile, -o OUTFILE
                        basename of outfile (stdout if ommitted)
Example:
``` ps1
python -m nlp.trainbow -s -n lem .\tests\hazop\causes.txt -d Causes -l Deviation -S 0.2 -R $(Get-Random)      
```