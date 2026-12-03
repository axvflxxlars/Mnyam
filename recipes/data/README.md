# Дані для бази

Довідники й демо-дані лежать тут у JSON, а не в коді: їх можна правити без змін у Python.

| Файл | Команда | Що в ньому |
| --- | --- | --- |
| `reference_data.json` | `python manage.py load_reference_data` | категорії та інгредієнти |
| `demo_data.json` | `python manage.py load_demo_data` | автори, рецепти з фото, лайки, коментарі, обране, підписки |

Обидві команди мають параметр `--file`, щоб завантажити інший файл того самого формату.
Повторний запуск нічого не дублює.

## Формат `reference_data.json`

```json
{"categories": ["Супи", "..."], "ingredients": ["Буряк", "..."]}
```

## Формат `demo_data.json`

- `authors` — імена демо-користувачів; пошта `<ім'я>@example.com`, пароль `Mnyam2026!` або `--password`.
- `recipes` — рецепти: `author`, `title`, `category`, `cooking_time`, `difficulty` (`easy`, `medium`, `hard`),
  `servings`, `description`, `tags`, `ingredients` (`name`, `amount`, `unit`), `steps` і `photo`
  (`url`, `author`, `license`, `source`). Категорії й інгредієнти мають бути в `reference_data.json`.
- `hidden_recipe` — рецепт, який одразу приховано модератором (для показу модерації).
- `follows` (`follower`, `author`), `likes` (`recipe`, `users`), `favorites` (`user`, `recipe`),
  `comments` (`recipe`, `author`, `text`) — посилаються на авторів і назви рецептів з цього ж файлу.

Помилки у файлі (неіснуючий автор, рецепт чи відсутнє поле) команда показує текстом і нічого не змінює в базі.

## Фото рецептів

Фото взято з [Wikimedia Commons](https://commons.wikimedia.org) під вільними ліцензіями; сайт показує їх
за посиланням, у репозиторії файлів фото немає. Ліцензії CC BY і CC BY-SA вимагають зазначати автора:

| Рецепт | Автор фото | Ліцензія |
| --- | --- | --- |
| Борщ український | [Juerg Vollmer](https://commons.wikimedia.org/wiki/File:Borscht_with_bread.jpg) | CC BY-SA 2.0 |
| Вареники з картоплею та смаженою цибулею | [DemieK07](https://commons.wikimedia.org/wiki/File:Varenyky_with_Potatoes_-_2026_-01.jpg) | CC BY-SA 4.0 |
| Сирники зі сметаною | [Off-shell](https://commons.wikimedia.org/wiki/File:Syrniki_with_fruits.jpg) | CC BY-SA 4.0 |
| Деруни | [Daniel Spils](https://commons.wikimedia.org/wiki/File:Potato_pancakes.jpg) | CC BY-SA 2.0 |
| Шарлотка з яблуками | [Alina Zienowicz](https://commons.wikimedia.org/wiki/File:POL_szarlotka.JPG) | Public domain |
| Медовик із заварним кремом | [Edinburgh blog](https://commons.wikimedia.org/wiki/File:Medovik.jpg) | CC BY 2.0 |
| Тонкі млинці на молоці | [Maksym Kozlenko](https://commons.wikimedia.org/wiki/File:Pancakes_-_%D0%9D%D0%B0%D0%BB%D0%B8%D1%81%D0%BD%D0%B8%D0%BA%D0%B8.jpg) | CC BY-SA 4.0 |
| Салат з печеним буряком і фетою | [Alex Sirac](https://commons.wikimedia.org/wiki/File:Goat_cheese_and_beet_salad_in_Hungary.jpg) | CC BY 4.0 |
| Грецький салат | [Armineaghayan](https://commons.wikimedia.org/wiki/File:Greek_Salad_from_Thessaloniki.jpg) | CC BY-SA 4.0 |
| Вівсянка з бананом і медом | [Shisma](https://commons.wikimedia.org/wiki/File:Banana_oatmeal.jpg) | CC BY 4.0 |
| Гречка з грибами та цибулею | [Ijon](https://commons.wikimedia.org/wiki/File:%D0%93%D1%80%D0%B5%D1%87%D0%BA%D0%B0_(%D0%BA%D0%B0%D1%88%D0%B0).jpg) | CC BY-SA 4.0 |
| Курка з овочами в духовці | [Daderot](https://commons.wikimedia.org/wiki/File:Chicken_and_vegetables,_roasted_-_Massachusetts.jpg) | CC0 |
| Голубці з м'ясом і рисом | [Stefaniafleur](https://commons.wikimedia.org/wiki/File:Holubtsi.jpg) | CC BY-SA 4.0 |
| Лосось з лимоном і зеленню | [MOs810](https://commons.wikimedia.org/wiki/File:Baked_salmon_with_dill_and_lemon.jpg) | CC BY-SA 3.0 |
| Компот з яблук і родзинок | [Ijon](https://commons.wikimedia.org/wiki/File:Ukrainian_uzvar.jpg) | CC BY 4.0 |
