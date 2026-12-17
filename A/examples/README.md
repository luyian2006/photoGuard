# 可共享合成样例

generate.py 为原创几何绘制和非个人数据二维码。人脸为线条/椭圆合成，无真人照片；二维码内容固定为公开演示字符串，不含真实隐私。允许团队将这些合成样例和生成脚本作为本课程交付材料分享。expected/ 全部是最终模型实跑输出，不能当作人工GT；选择记录、三种处理、Mask和C展示JSON均可追溯。

face: 1张合成正脸；qr: 白底1个QR；mixed: 合成脸+1个QR；multi_small_edge_occluded: 2个脸（一个有遮挡）+3个QR（含80px边缘码）；blank无目标；exif为mixed附EXIF=6的JPEG。候选数可大于GT，有误报；exif未检出旋转后的合成脸。qr_fullframe_failure包含1个铺满画面的QR，已实测漏检，见docs/evidence/synthetic_failure.json。
