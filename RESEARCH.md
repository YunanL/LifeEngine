# 人工生命宠物机器人论文研究

检索与核对日期：2026 年 11 月 29 日。研究问题是：如何让只有眼睛与振动输出的肩戴式宠物，通过内在动机和共同经历改变行为，并将重训练放在云端。

下文区分论文已建立的结果与本项目的设计推论。引用优先使用论文出版社、作者机构和作者提交的预印本。全文阅读集中于可获取的方法与实验限制；其余条目依据作者摘要、发表记录和结论，不声称复现了算法。下面十篇文献没有共同验证一个“ESP32 上的开放式生命系统”，需要我们自己完成集成和长期实验。

## 最值得先读的五篇

| 顺序 | 论文 | 阅读目的 |
| --- | --- | --- |
| 1 | Keramati 与 Gutkin，2014，内稳态强化学习 | 给宠物一个持续调节自身状态的动机来源 |
| 2 | Oudeyer 等，2007，内在动机与学习进步 | 让探索有方向，避免被纯随机刺激吸引 |
| 3 | Moerland 等，2018，情绪与强化学习综述 | 把情绪放进决策机制，而不只做表情分类 |
| 4 | Maroto-Gómez 等，2025，自适应偏好与情绪反应 | 了解最接近本项目的实现及短期实验证据的边界 |
| 5 | Lesort 等，2020，机器人持续学习综述 | 处理新经验覆盖旧习惯、数据变化和学习评估 |

## 十篇相关论文

### 内部需求如何成为动机

**Mehdi Keramati 与 Boris Gutkin，2014。Homeostatic reinforcement learning for integrating reward collection and physiological stability。eLife 3:e04811。**

论文建立了连接内稳态调节与强化学习的理论框架：奖励与满足生理需求的结果关联，学习受到内部状态调节，并讨论预测性行为如何预防未来的内稳态偏离。这是理论与计算研究，不是宠物机器人用户实验。[论文](https://elifesciences.org/articles/04811) · [作者摘要与书目信息](https://pubmed.ncbi.nlm.nih.gov/25457346/)

本项目启发：同一种触摸的价值取决于当前状态。缺少互动时可能有价值，刺激饱和时价值降低；行为结果改变下一次评价。这里的社交需求、舒适度是工程变量，不能直接继承论文对生理变量的结论。

### 好奇心如何避免无意义随机

**Pierre-Yves Oudeyer、Frédéric Kaplan 与 Verena V. Hafner，2007。Intrinsic Motivation Systems for Autonomous Mental Development。IEEE Transactions on Evolutionary Computation 11(2)，265–286。**

Intelligent Adaptive Curiosity 将学习进步作为探索驱动，使机器人偏向既不是完全可预测、也不是完全不可预测的情境。论文展示了逐渐增加活动复杂度的发展轨迹。[出版社与 DOI](https://doi.org/10.1109/TEVC.2006.890271) · [论文全文](https://www.cs.swarthmore.edu/~meeden/DevelopmentalRobotics/iac07.pdf)

本项目启发：关注“我现在还能学会什么”，例如主人某种触摸节奏，而非简单追逐新奇或声音强度。学习进步须在相同情境的独立样本上估计，不能把训练误差下降直接当作已学会。该论文的动作和环境与肩戴式宠物不同。

### 情绪如何参与学习与决策

**Thomas M. Moerland、Joost Broekens 与 Catholijn M. Jonker，2018 期刊卷期，2017 在线发表。Emotion in reinforcement learning agents and robots: a survey。Machine Learning 107，443–480。**

综述梳理了从内稳态、情境评价等维度构造计算情绪，以及情绪如何影响学习、动机、行为选择和社会表达。它提供设计框架，没有给出一个通用的“真实情感”算法。[期刊论文](https://doi.org/10.1007/s10994-017-5666-0) · [作者预印本](https://arxiv.org/abs/1705.05172)

本项目启发：让情绪是对需求变化、预测误差、可控性及结果评价的连续表示。开心、紧张、犹豫等名字用于解释这些组合，不作为覆盖所有情境的固定分支。

### 如何从主人反馈中学习

**W. Bradley Knox、Peter Stone 与 Cynthia Breazeal，2013。Training a Robot via Human Feedback: A Case Study。International Conference on Social Robotics。**

研究将 TAMER 人类评价反馈框架用于实体机器人，展示了通过人的数值评价学习多种行为，并讨论实体机器人学习过程的可理解性问题。[作者机构论文页与全文入口](https://www.cs.utexas.edu/~pstone/Papers/bib2html/b2hd-ICSR13-knox.html)

本项目启发：原型阶段允许主人偶尔明确表示“喜欢这次反应”或“这次不合适”，帮助学习行为偏好。普通触摸不能自动等同于正奖励，主人没有回应也不能自动记为负反馈。此项研究不支持把所有被动传感信号直接解释为人的满意度。

### 持续学习如何保留旧经验

**Timothée Lesort、Vincenzo Lomonaco、Andrei Stoian、Davide Maltoni、David Filliat 与 Natalia Díaz-Rodríguez，2020。Continual learning for robotics: Definition, framework, learning strategies, opportunities and challenges。Information Fusion 58，52–68。2019 年预印本。**

综述讨论机器人面对连续、变化的数据时如何学习新知识并保留旧知识，以及相应的学习策略、评测和资源约束。论文也指出静态数据集的表现不能直接代表真实机器人持续学习能力。[作者预印本](https://arxiv.org/abs/1907.00182) · [期刊论文](https://www.sciencedirect.com/science/article/pii/S1566253519307377)

本项目启发：云端训练同时回放近期与重要旧经历，固定一组历史情境做回归检查，按版本更新和回滚。不能将每日重训或记忆越来越多直接称为持续学习成功。

### 云端如何搜索不同的表达方式

**Jean-Baptiste Mouret 与 Jeff Clune，2015。Illuminating search spaces by mapping elites。arXiv:1504.04909。**

MAP-Elites 在人为选择的行为描述维度上保存不同区域的高表现解，目标包括多样性，而非只保留一个总分最高的解。论文涉及模拟与实体软体机器人等领域，不是长期陪伴研究。[作者预印本](https://arxiv.org/abs/1504.04909)

本项目启发：在云端探索“注视持续时间、眼睑不对称、振动节奏”等表达组合，保存多种可辨识风格。描述维度、质量函数及安全边界仍由人设计；算法不能保证自然涌现出主人喜爱的个性。只将通过筛选的少量候选用于真实互动。

### 自主性是否能被人感受到

**Marcus M. Scheunemann、Christoph Salge、Daniel Polani 与 Kerstin Dautenhahn。Human Perception of Intrinsically Motivated Autonomy in Human-Robot Interaction。2020 年预印本，2021 年修订版。**

研究以 24 人的被试内实验比较自主、内在动机驱动行为和反应式基线，在 Sphero BB8 平台上观察到前者的 Warmth 感知更高。这里的结论限定于该平台、实验设计与感知维度。[作者预印本与版本记录](https://arxiv.org/abs/2002.05936)

本项目启发：少量但自洽的自主行为值得测试。机器人有自己的注意节奏可能比增加大量动画更有价值；是否适用于静态肩戴宠物仍需对照实验。

### 长期关系怎样评估

**Kayla Matheus、Rebecca Ramnauth、Brian Scassellati 与 Nicole Salomons，2025。Long-Term Interactions with Social Robots: Trends, Insights, and Recommendations。ACM Transactions on Human-Robot Interaction 14(3)，Article 55。**

综述分析了 2003–2023 年的 120 项长期 HRI 研究，整理交互场景、评测方式及研究缺口，并给出后续研究建议。它是研究方法依据，不证明某种陪伴架构必然有效。[期刊论文](https://doi.org/10.1145/3729539) · [作者机构稿件](https://scazlab.yale.edu/sites/default/files/files/Long_term_HRI_camera_ready.pdf)

本项目启发：区分第一天的新鲜感与数周后的稳定价值。应重复测量打扰程度、表达理解、个体辨认和关系连续性，而不是只看单次试玩满意度或在线时长。

全文也指出，新鲜感消退不存在通用的固定时间；研究者需要在具体情境中用数据论证。因此，项目选择数周观察不代表时间一到就已排除新鲜感。

### 最接近本项目的偏好学习系统

**Marcos Maroto-Gómez、Sofía Álvarez-Arias、Juan Rodríguez-Huelves、Arecia Segura-Bencomo 与 María Malfaz，2025。A Robot Companion with Adaptive Object Preferences and Emotional Responses Enhances Naturalness in Human–Robot Interaction。Electronics 14(18)，3711。**

论文在 Mini 机器人上结合内部需求、物体偏好更新和情绪表达。35 人研究中，带偏好与情绪的条件在部分自然性感知维度上更好，但 Likeability 和 Sociability 未显著提高。[论文全文](https://www.mdpi.com/2079-9292/14/18/3711)

重要限制：实验约 8–10 分钟；为使短时实验出现足够反应，预设了部分喜好。作者明确提出需要更长时间观察适应。其情绪种类和表达映射也经过设计，因此不是“没有规则、自由成长”已经成功的证据。

本项目启发：先证明偏好真的影响行为，再验证长期适应；吸收其需求与偏好耦合思路，不直接照搬依赖语言请求、虚构喂养需求的交互设计。

### 人工感觉的概念启发

**Kingson Man 与 Antonio Damasio，2019。Homeostasis and soft robotics in the design of feeling machines。Nature Machine Intelligence 1，446–452。Perspective。**

文章讨论以内稳态和身体调节为基础构造类似感觉机器的可能性。它是一篇观点论文，不是证明机器人具有主观感觉或意识的实验证据。[出版社页面与摘要](https://www.nature.com/articles/s42256-019-0103-7)

本项目启发：内部状态应与身体约束相联系。真实电池电量、活动预算、感官负担需要区分；不能仅为了显得有情绪而增加大量缺乏行为作用的“激素”数值。

## 对本项目的综合推论

最有依据的组合是：内稳态动机、学习进步驱动的探索、带不确定性的偏好学习、经验回放以及长期人机交互评测。它们分别有研究基础，组合成我们的产品是一个待验证的工程与研究方案。

“没有 hard code”应落实为减少事件到情绪、情绪到动作的固定映射，逐步学习评价、结果预测和策略。身体能力、安全限制、学习目标和更新治理仍需明确设计。

建议第一项实验直接回答：出生参数相同的两只宠物，经历不同的互动后，是否在相同测试刺激下形成稳定、可辨认、可回溯的行为差异？通过后再增加云端表达搜索，避免将随机变化、人工预设或版本升级误称为进化。

## 嵌入式实现资料

Espressif 的 ESP-DL 文档提供模型量化、转换与部署路径，并区分不同 ESP 芯片的支持情况。它支持将云端训练的小模型带回设备的方向，但不保证任何模型在双屏、摄像头同时运行时达到实时目标。实际板卡、算子、内存与并发负载必须实测。[ESP-DL 官方入门](https://docs.espressif.com/projects/esp-dl/en/latest/getting_started/readme.html) · [模型量化](https://docs.espressif.com/projects/esp-dl/en/latest/tutorials/how_to_quantize_model.html)
