# Điểm tin sáng

Bản tin điểm tin hằng ngày cho một người đọc ở Việt Nam: tin trong nước, tin Nhật Bản và tin thế giới, bằng tiếng Việt.

## Language

**Bài**:
Một bài viết của một báo. Là nguyên liệu đầu vào, không bao giờ hiện thẳng trong bản tin.
_Avoid_: tin, article

**Tin**:
Một sự kiện, gộp từ một hay nhiều **Bài** có tiêu đề gần giống nhau của nhiều báo cùng khu vực. Tiêu đề và tóm tắt giữ ngôn ngữ gốc của báo. Là một mục đánh số trong **Bản tin**.
_Avoid_: bài, news item

**Bản tin**:
Tờ điểm tin của một ngày (ví dụ bản tin ngày 21/12), gồm khoảng 22 **Tin**, mỗi bản tin một ngày.
_Avoid_: số báo, digest, edition

**Khu vực**:
Một trong ba: Việt Nam, Nhật Bản, Thế giới. Một **Tin** thuộc đúng một khu vực, lấy theo khu vực của báo trong `config/sources.yml` (không có AI để xét nơi sự kiện xảy ra).
_Avoid_: vùng, nguồn

**Chủ đề**:
Một trong bốn: Kinh tế, Chính trị, Công nghệ, Thể thao; lấy theo feed chuyên đề hoặc đoán theo từ khoá trong tiêu đề; không đoán được thì Xã hội (tối đa 2 **Tin** mỗi **Khu vực**).
_Avoid_: chuyên mục, danh mục

**Đọc trong 1 phút**:
5 **Tin** điểm cao nhất toàn **Bản tin**, đặt ở đầu trang.

**Thị trường**:
Khung số liệu (vàng, tỷ giá, chỉ số chứng khoán, xăng) lấy trực tiếp bằng code từ API công khai. Không phải **Tin**.

**Thời tiết**:
Khung số liệu thời tiết của các thành phố đã chọn. Không phải **Tin**.

## Relationships

- Một **Bản tin** có nhiều **Tin**; mỗi **Tin** thuộc đúng một **Khu vực** và một **Chủ đề**.
- Một **Tin** gộp một hay nhiều **Bài**; nhiều báo cùng đưa thì điểm cao hơn.
- **Đọc trong 1 phút** chọn từ các **Tin** của **Bản tin**.
- **Thị trường** và **Thời tiết** đứng cạnh **Tin**, không nằm trong danh sách **Tin**.

## Example dialogue

> **Người đọc:** Sao tin giá dầu không nằm ở Thế giới?
> **Dev:** Vì tác động chính của nó là lên giá xăng trong nước, nên **Tin** đó thuộc **Khu vực** Việt Nam, **Chủ đề** Kinh tế. Một **Tin** chỉ nằm ở một **Khu vực**.

## Flagged ambiguities

- "tin" từng được dùng cho cả **Bài**, **Tin** và **Bản tin**: đã tách thành ba thuật ngữ.
