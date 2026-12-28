"""Spoken AI/ML explanations with one example and question-specific depth."""
import re

_TOPIC = re.compile(
    r"\b(?:ai|ml|aiml|artificial intelligence|machine learning|deep learning|neural networks?|"
    r"(?:un)?supervised learning|reinforcement learning|classification|regression|clustering|"
    r"overfitting|underfitting|regularization|gradient descent|backpropagation|decision trees?|"
    r"random forests?|cross.validation|data leakage|confusion matrix|precision (?:and|vs\.?|versus|or) recall|"
    r"recall (?:and|vs\.?|versus|or) precision|roc.auc|class imbalance|imbalanced (?:data|classes)|"
    r"tokenization|self.attention|attention mechanism|cosine similarity|vector search|"
    r"train.test split|feature scaling|hyperparameters?|xgboost|svm|k.means|"
    r"f1[ -]?score|feature engineering|bias.variance|llms?|large language models?|transformers?|"
    r"embeddings?|vector databases?|rag|retrieval.augmented generation|mcp|a2a|"
    r"fine.tuning|hallucinations?|nlp|pytorch|tensorflow|scikit.learn|whisper)\b", re.I)

_EXAMPLES = {
    "machine learning": (
        "Machine learning is a way to teach a computer to make predictions by learning patterns from examples.\n\n"
        "Take a spam filter. It learns from emails marked as spam or legitimate, then uses those patterns to classify a new email."),
    "overfitting": (
        "Overfitting happens when a model learns details that only work well on its training data. "
        "It can score very well there and still struggle with new examples.\n\n"
        "For instance, a spam filter might memorize sender addresses and miss similar spam from new senders."),
    "rag": (
        "RAG stands for retrieval-augmented generation. It gives a language model relevant information to use when answering a question.\n\n"
        "For example, if someone asks about a refund, the system first retrieves the relevant policy section. "
        "The model then uses that passage to explain which purchases qualify."),
    "precision and recall": (
        "Precision tells us how many of the items we flagged were actually positive. "
        "Recall tells us how many of the real positives we caught.\n\n"
        "If a filter flags 10 emails and 8 are spam, precision is 80%. "
        "If there were 16 spam emails in total, recall is 50%."),
}


def spoken_ml(system, user, question, analysis, kind, resolution):
    """Return prompts and whether to preserve conversational prose on display."""
    topic = question
    if resolution.followup and not _TOPIC.search(question):
        topic = resolution.resolved_question or question
    if kind == "debugging":
        return _rag_check(system, topic, question), user, False
    if (analysis.requires_code or kind not in {"conceptual", "behavioral"}
            or not (_TOPIC.search(question) or
                    (resolution.followup and _TOPIC.search(resolution.resolved_question or "")))
            or re.search(r"\b(?:table|headings|bullet points|json format)\b", question, re.I)):
        return system, user, False
    # Replace the general definition template that otherwise mandates three headings.
    if system.startswith(("Use the headings Definition", "Answer each topic in order using exactly")):
        system = "Answer every topic in order. Use plain spoken English."
        if not resolution.followup and not analysis.project_related and analysis.source != "screenshot":
            user = question
    system += ("\nSpeak naturally to an interviewer. Give the answer in the first sentence. "
               "Use short paragraphs without section labels. Explain technical terms as you use them. "
               "Use one concrete example and stop. Never invent personal experience, datasets or results.")
    if resolution.followup:
        system += " Continue the same example and answer only the new point."
    if re.search(r"\b(?:compare|vs|versus|difference|choose|prefer)\b", question, re.I):
        system += " Contrast the choices on the same task. Say when each is useful and why."
    # A comparison may also request evaluation. Avoid treating "test set" as a verb.
    if re.search(r"\b(?:evaluat(?:e|ion)|measure|improve|diagnose|test(?![ -](?:set|split|data))|debug|validate)\b", question, re.I):
        system += (" State the failure to check, a baseline, a relevant metric and how to validate "
                   "on unseen examples. Distinguish proposed tests from real results.")
    elif re.search(r"\b(?:how|under the hood|works?)\b", question, re.I):
        system += " Trace one input to its output. Distinguish training from inference when relevant."
    if re.search(r"\b(?:precision|recall|f1[ -]?score|class imbalance|imbalanced)\b", topic, re.I):
        system += (" For classification, name the positive class. Precision is TP/(TP+FP) and "
                   "recall is TP/(TP+FN). Tie the metric to the cost of false alarms or missed cases. "
                   "Use the same counts throughout a numerical example.")
    if re.search(r"\b(?:data leakage|cross.validation|train.test split|feature scaling)\b", topic, re.I):
        system += (" Split before fitting preprocessing. Fit it on the training portion of each fold. "
                   "Reserve the test set for final evaluation. Respect time or group boundaries when relevant.")
    return _rag_check(system, topic, question), user, True


def _rag_check(system, topic, question):
    if re.search(r"\b(?:rag|retrieval.augmented generation)\b", topic, re.I) and re.search(
            r"\b(?:evaluate|measure|fail\w*|debug|improve|wrong|hallucinat\w*)\b", question, re.I):
        system += (" Check whether the correct passage appears in the top k results, then check "
                   "whether the answer is supported by that passage. Separate retrieval from generation errors.")
    return system


def short_example(question):
    match = re.fullmatch(r"(?:what is the difference between|what is|what's|define|explain) (.+?)",
                         question.strip().lower().rstrip("?.!"))
    return _EXAMPLES.get(match[1], "") if match else ""
