# 第三方说明

frozen_face.py 由本项目既有F7实验函数提取，源文件及SHA在provenance.json；仅移除实验调度及历史路径依赖，函数预处理、解码、裁正、NMS、去重、融合保留。SCRFD适配逻辑参考 InsightFace detection/scrfd（该子树Apache-2.0，根政策代码MIT），权重独立限定非商业研究。保留上游 https://github.com/deepinsight/insightface/tree/master/detection/scrfd 。YuNet MIT文本在models/LICENSE.YuNet，官方训练工程采用BSD-3-Clause。依赖各自许可随Python发行版保留。YOLO依赖AGPL-3.0/Enterprise；本目录尚未替团队选择或变更整体仓库许可证，不代表公开发布合规已放行。
