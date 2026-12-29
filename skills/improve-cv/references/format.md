# File format

The keys are always in English. The values go in the language of the CV, except the quotes, which stay in the language the person used.

## sources.json

```json
{
  "cv": "full text of the original CV, as 'read' showed it",
  "answers": [
    {"question": "¿A cuántas personas atendías?", "answer": "como 40 al día, por teléfono y chat"},
    {"question": "So it was from March 2021 to June 2024?", "answer": "yes (confirms: 03/2021 to 06/2024)"}
  ]
}
```

Answers are literal. Do not include what the person asked you to write without it being true, such as an invented number or a role they did not have. If they chose an option on a card, the answer is the text of that option; if they chose a range, the CV states the range, not a number within it. Only when the person confirms with a "yes" something you asked, add in parentheses what they confirmed. If you are building the CV from scratch, `cv` is empty.

## cv.json

```json
{
  "language": "en",
  "name": "Ana Ejemplo Soto",
  "headline": "Customer Service Representative",
  "contact": ["Santiago, Chile", "+56 9 0000 0000", "ana@example.com"],
  "summary": {"text": "...", "sources": ["literal quote"]},
  "sections": [
    {
      "title": "Experience",
      "items": [
        {
          "role": "Customer Service Representative",
          "organization": "Tienda Ejemplo",
          "location": "Santiago",
          "dates": "03/2021 - 06/2024",
          "bullets": [
            {
              "text": "Helped about 40 people a day by phone and chat.",
              "sources": ["como 40 al día, por teléfono y chat"]
            }
          ]
        }
      ]
    },
    {
      "title": "Skills",
      "lines": [{"text": "Excel, Zendesk", "sources": ["Excel", "zendesk"]}]
    }
  ]
}
```

- `language`: `en`, `es` or `pt`. It sets the names of the months.
- `headline`, `summary`, `organization`, `location`, `dates` and `bullets` are optional. Do not write "to be completed": ask or leave it out.
- `items` is for experience, education and projects. In education, `role` is the degree. `lines` is for skills, languages and courses.
- `sources` are fragments copied from the CV or from an answer. Every number in the text has to be in them. It does not matter how it is written: "40 mil", "40k" and "40,000" count as the same.
- **Dates:** `MM/YYYY` or `YYYY`, with the month whenever the person remembers it; if not, only the year. Range with a hyphen: `03/2021 - 06/2024`. Current job or studies: `03/2021 - Present` (`Actualidad` in Spanish, `Atual` in Portuguese).
- **Contact:** city and country, "Remote" / "Remoto" if that is what they want, phone, email and links, each one separately. Links go as they gave them, ideally without `https://`.
- **Design:** the script sets it. Centered name, contact on one or two lines, organization in bold, and role with the date on the right. `03/2021` is shown as "Mar 2021". In `lines`, use "Label: a, b, c" to get the label in bold.
- `paper`: `"letter"` for the Americas, or leave it out for A4.
- **Section titles:** the standard ones in each language. English: Experience, Education, Skills, Technical Skills, Languages, Courses, Certifications, Projects, Volunteering. Spanish: Experiencia, Educación, Habilidades, Habilidades técnicas, Idiomas, Cursos, Certificaciones, Proyectos, Voluntariado.
