# Mejorar CV (Improve your CV)

A Claude skill that improves your CV by talking with you, **in English or Spanish**. You upload your CV, answer a few simple questions and get a clear version in your own words, as a Google Doc or PDF.

[Léelo en español](#en-español)

![Sample CV of a fictional person, in one column, with contact details, skills and experience as plain text](example.png)

*Example with a fictional person.*

## What it does

- **It asks before it writes.** For your most important jobs it looks for three things: what the problem was, what you did and what improved.
- **It doesn't make things up.** Every line comes from your CV or from one of your answers. Before delivering, a script checks that the quotes exist and that there are no new numbers.
- **It reads well.** One column, with no tables, photos or icons. The script extracts the text of the PDF and checks that it comes out complete and in order.
- **It speaks your language.** Answer in English or Spanish, and get the CV in either one. You can answer in Spanish and get your CV in English.
- **It adapts.** You can paste a job posting or start without a CV.

It doesn't guarantee that you will pass every filter, that an AI detector will show 0% or that you will get an interview. Nobody can promise that.

## How to use it

Attach your CV as a PDF or Word file and write, for example:

- "Improve my CV."
- "Tailor my CV to this job", and paste the posting.
- "Busco trabajo remoto en Estados Unidos. Pasa mi CV a inglés."
- "I don't have a CV. Help me write my first one."

Answer in your own words. You can skip any question, and nothing is created until you approve the text.

## Install

**On claude.ai or the app:** turn on code execution in settings, download `mejorar-cv.zip` from [Releases](https://github.com/irenehl/mejorar-cv/releases) and upload it from the plugins page, with Upload skill.

**In Claude Code:**

```
/plugin marketplace add irenehl/mejorar-cv
/plugin install mejorar-cv@mejorar-cv
```

To create the PDF, the script uses Python 3.9 or later with the `reportlab` and `pypdf` libraries. The skill doesn't install anything. If they are missing, it still creates the version for Google Docs.

## Your data

- The skill has no server, collects no data and uses no analytics. Everything happens in your conversation with Claude, under the privacy settings of your account.
- The files it creates stay in the folder of that conversation or the one you choose. They include your CV and your answers: delete them when you no longer need them.
- It only creates a file in Google Drive if you connected your account and choose it at the end. The skill doesn't share that file with anyone.
- If the CV belongs to someone else, ask for their permission before uploading it.

## Troubleshooting

- **It can't read the PDF:** it may be a photo or a scan. Upload the original file or a Word version.
- **Google Docs doesn't show up:** connect Google Drive in the connector settings and ask again.
- **A sentence doesn't sound like you:** say so and it will be changed before the file is created.

For questions or bugs, [open an issue](https://github.com/irenehl/mejorar-cv/issues) in English or Spanish. Don't attach your real CV: issues are public.

## En español

Una skill para Claude que mejora tu CV conversando contigo, en español o en inglés. Subes tu CV, respondes unas preguntas simples y recibes una versión clara, con tus palabras, en Google Docs o PDF. No inventa datos ni números, y nada se genera hasta que apruebes el texto.

**Para instalarla en claude.ai o la app:** activa la ejecución de código en la configuración, descarga `mejorar-cv.zip` desde [Releases](https://github.com/irenehl/mejorar-cv/releases) y súbelo desde la página de plugins, en Upload skill. Después adjunta tu CV y escribe "Mejora mi CV".

**Tus datos:** la skill no tiene servidor ni recopila nada. Solo crea un archivo en tu Google Drive si lo eliges al final, y no lo comparte con nadie.

## Credits and license

The advice for technology profiles takes ideas from [Agus Bellini's guide](https://x.com/soyagusbellini/status/2092664865160671547) (in Spanish). Agus is not involved in this project.

Code and instructions under the [MIT license](LICENSE). The Roboto and Gabarito fonts use the SIL Open Font License, included in `skills/mejorar-cv/assets`.
