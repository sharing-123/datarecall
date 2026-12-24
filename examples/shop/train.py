from datasets import load_dataset
from sklearn.datasets import load_boston

corpus = load_dataset("the_pile_books3", split="train")
X, y = load_boston(return_X_y=True)
