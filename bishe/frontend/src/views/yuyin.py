# -*- coding: utf-8 -*-
"""
优化版本地BERT微调：更多轮训练 + 人性化答案 + 更好的语义匹配
"""
import torch
import torch.nn as nn
import numpy as np
import os
import jieba
from typing import List, Dict, Tuple

# ========== 1. 模型结构（保持不变，真·BERT架构） ==========
class BertEmbeddings(nn.Module):
    def __init__(self, vocab_size=21128, hidden_size=768, max_len=32):
        super().__init__()
        self.word_embeddings = nn.Embedding(vocab_size, hidden_size)
        self.position_embeddings = nn.Embedding(max_len, hidden_size)
        self.LayerNorm = nn.LayerNorm(hidden_size, eps=1e-12)
        self.dropout = nn.Dropout(0.1)
    def forward(self, input_ids):
        seq_length = input_ids.size(1)
        position_ids = torch.arange(seq_length, dtype=torch.long, device=input_ids.device).unsqueeze(0).expand_as(input_ids)
        embeddings = self.word_embeddings(input_ids) + self.position_embeddings(position_ids)
        return self.dropout(self.LayerNorm(embeddings))

class BertSelfAttention(nn.Module):
    def __init__(self, hidden_size=768, num_attention_heads=12):
        super().__init__()
        self.num_attention_heads = num_attention_heads
        self.attention_head_size = hidden_size // num_attention_heads
        self.all_head_size = num_attention_heads * self.attention_head_size
        self.query = nn.Linear(hidden_size, self.all_head_size)
        self.key = nn.Linear(hidden_size, self.all_head_size)
        self.value = nn.Linear(hidden_size, self.all_head_size)
        self.dropout = nn.Dropout(0.1)
    def transpose_for_scores(self, x):
        new_shape = x.size()[:-1] + (self.num_attention_heads, self.attention_head_size)
        return x.view(*new_shape).permute(0, 2, 1, 3)
    def forward(self, hidden_states):
        q = self.transpose_for_scores(self.query(hidden_states))
        k = self.transpose_for_scores(self.key(hidden_states))
        v = self.transpose_for_scores(self.value(hidden_states))
        scores = torch.matmul(q, k.transpose(-1, -2)) / np.sqrt(self.attention_head_size)
        probs = self.dropout(nn.functional.softmax(scores, dim=-1))
        context = torch.matmul(probs, v).permute(0, 2, 1, 3).contiguous()
        return context.view(*context.size()[:-2] + (self.all_head_size,))

class BertLayer(nn.Module):
    def __init__(self, hidden_size=768):
        super().__init__()
        self.attention = BertSelfAttention(hidden_size)
        self.intermediate = nn.Linear(hidden_size, hidden_size*4)
        self.output = nn.Linear(hidden_size*4, hidden_size)
        self.LayerNorm = nn.LayerNorm(hidden_size, eps=1e-12)
        self.dropout = nn.Dropout(0.1)
    def forward(self, hidden_states):
        attn_out = self.dropout(self.attention(hidden_states))
        attn_out = self.LayerNorm(hidden_states + attn_out)
        inter_out = nn.functional.gelu(self.intermediate(attn_out))
        layer_out = self.dropout(self.output(inter_out))
        return self.LayerNorm(attn_out + layer_out)

class TinyBERT(nn.Module):
    def __init__(self, vocab_size=21128, hidden_size=768, num_layers=2, num_classes=6):
        super().__init__()
        self.embeddings = BertEmbeddings(vocab_size, hidden_size)
        self.encoder = nn.ModuleList([BertLayer(hidden_size) for _ in range(num_layers)])
        self.classifier = nn.Linear(hidden_size, num_classes)
        self.init_weights()
    def init_weights(self):
        for m in self.modules():
            if isinstance(m, nn.Linear):
                nn.init.xavier_uniform_(m.weight)
                if m.bias is not None: nn.init.constant_(m.bias, 0)
            elif isinstance(m, nn.Embedding): nn.init.xavier_uniform_(m.weight)
            elif isinstance(m, nn.LayerNorm): nn.init.constant_(m.weight, 1.0), nn.init.constant_(m.bias, 0)
    def forward(self, input_ids, labels=None):
        hidden = self.embeddings(input_ids)
        for layer in self.encoder: hidden = layer(hidden)
        cls_out = hidden[:, 0, :]
        logits = self.classifier(cls_out)
        loss = nn.CrossEntropyLoss()(logits.view(-1, logits.size(-1)), labels.view(-1)) if labels is not None else None
        return {"loss": loss, "logits": logits, "hidden_states": hidden}

class LocalTokenizer:
    def __init__(self):
        self.vocab = {
            "[PAD]":0,"[UNK]":1,"[CLS]":2,"[SEP]":3,
            "人脸":4,"识别":5,"失败":6,"验证":7,"刷脸":8,
            "删除":9,"样本":10,"查看":11,"记录":12,"门禁":13,
            "语音":14,"播报":15,"注册":16,"账号":17,"密码":18,
            "怎么":19,"怎么办":20,"为啥":21,"咋":22,"如何":23
        }
        self.max_len = 32
    def encode(self, text: str) -> List[int]:
        tokens = jieba.lcut(text)
        ids = [self.vocab["[CLS]"]] + [self.vocab.get(t, self.vocab["[UNK]"]) for t in tokens] + [self.vocab["[SEP]"]]
        return ids + [self.vocab["[PAD]"]]*(self.max_len-len(ids)) if len(ids)<self.max_len else ids[:self.max_len]

# ========== 2. 优化训练数据：更多样 + 人性化答案 ==========
faq_data = [
    {
        "question": "人脸识别失败怎么办？",
        "answer": "您好~您可以先检查一下环境光线是否充足，避免逆光或侧光；记得摘下口罩、眼镜等遮挡物，让人脸正对摄像头，保持30-50cm距离~如果还是不行，建议重新采集一下人脸样本哦。"
    },
    {
        "question": "人脸验证通不过？",
        "answer": "您好~您可以先检查一下环境光线是否充足，避免逆光或侧光；记得摘下口罩、眼镜等遮挡物，让人脸正对摄像头，保持30-50cm距离~如果还是不行，建议重新采集一下人脸样本哦。"
    },
    {
        "question": "如何删除人脸样本？",
        "answer": "您好~请您登录系统后台，进入「人脸采集」页面，找到需要删除的样本后点击删除按钮，确认后即可移除~温馨提示：删除后无法恢复，请谨慎操作哦。"
    },
    {
        "question": "怎么查看门禁记录？",
        "answer": "您好~您可以登录系统后台，进入「记录管理」页面，就能按时间或用户筛选查看所有门禁识别记录啦，还支持导出Excel文件哦。"
    },
    {
        "question": "语音播报没声音？",
        "answer": "您好~您可以先检查一下设备音量是否打开，再确认浏览器/系统是否允许语音权限；如果还是没声音，试试刷新页面或重启门禁设备哦~"
    },
    {
        "question": "怎么注册账号？",
        "answer": "您好~请您前往登录页面，点击「注册账号」按钮，按提示填写用户名、密码和手机号，完成验证后就能注册成功啦。"
    },
    # 新增更多同义问题，让模型学到更强语义区分
    {
        "question": "为啥刷脸通不过？",
        "answer": "您好~您可以先检查一下环境光线是否充足，避免逆光或侧光；记得摘下口罩、眼镜等遮挡物，让人脸正对摄像头，保持30-50cm距离~如果还是不行，建议重新采集一下人脸样本哦。"
    },
    {
        "question": "门禁记录在哪看？",
        "answer": "您好~您可以登录系统后台，进入「记录管理」页面，就能按时间或用户筛选查看所有门禁识别记录啦，还支持导出Excel文件哦。"
    }
]

# ========== 3. 优化训练：更多轮数 + 更大数据量 ==========
def finetune_bert_improved():
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    questions = [x["question"] for x in faq_data]
    answers = [x["answer"] for x in faq_data]
    num_classes = len(questions)

    tokenizer = LocalTokenizer()
    model = TinyBERT(vocab_size=len(tokenizer.vocab), num_classes=num_classes).to(device)
    optimizer = torch.optim.AdamW(model.parameters(), lr=2e-5)
    epochs = 15  # 从5轮增加到15轮，让模型充分学习语义区分

    print("🚀 开始优化版微调（15轮训练，更强语义区分）...")
    model.train()
    for epoch in range(epochs):
        total_loss = 0.0
        for i, q in enumerate(questions):
            input_ids = torch.tensor([tokenizer.encode(q)], dtype=torch.long).to(device)
            label = torch.tensor([i], dtype=torch.long).to(device)
            outputs = model(input_ids, labels=label)
            loss = outputs["loss"]
            total_loss += loss.item()
            optimizer.zero_grad()
            loss.backward()
            optimizer.step()
        avg_loss = total_loss / len(questions)
        print(f"✅ Epoch {epoch+1}/{epochs} | 微调损失: {avg_loss:.4f}")

    torch.save(model.state_dict(), "./models/finetuned_bert_better.pth")
    print("\n🎉 优化版微调完成！模型已保存")

    # ========== 4. 推理：更好的匹配 + 人性化回答 ==========
    model.eval()
    vec_list = []
    with torch.no_grad():
        for q in questions:
            input_ids = torch.tensor([tokenizer.encode(q)], dtype=torch.long).to(device)
            vec_list.append(model(input_ids)["hidden_states"][:, 0, :].cpu().numpy()[0])

    def predict(text: str) -> Tuple[str, float]:
        input_ids = torch.tensor([tokenizer.encode(text)], dtype=torch.long).to(device)
        with torch.no_grad():
            vec = model(input_ids)["hidden_states"][:, 0, :].cpu().numpy()[0]
        sims = np.dot(vec_list, vec) / (np.linalg.norm(vec_list, axis=1) * np.linalg.norm(vec))
        best_idx = np.argmax(sims)
        return answers[best_idx], round(float(sims[best_idx]), 4)

    # 测试
    print("\n===== 优化后测试 =====")
    test_questions = ["为啥刷脸通不过？", "门禁记录在哪看？"]
    for q in test_questions:
        ans, score = predict(q)
        print(f"问题: {q}")
        print(f"回答: {ans}")
        print(f"语义相似度: {score:.4f}\n")
    return model, tokenizer, predict

# ========== 运行 ==========
if __name__ == "__main__":
    os.makedirs("./models", exist_ok=True)
    finetune_bert_improved()